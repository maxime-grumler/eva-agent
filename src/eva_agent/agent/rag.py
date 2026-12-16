"""RAG baseline: retrieve passages once, answer in one call, no tools.

It gets the same method description, assumptions, prior-year values and market values as the
agent's tools use, but not the validated metrics of the current report. The comparison therefore
measures two things together: access to checked inputs and calculation in code. It does not show
how well the model calculates; for that, the baseline would need the same validated inputs.

Since v2 the baseline is stronger: besides the top passages it always sees the full income
statement and balance sheet pages of every company the question is about. v1 used only the
eight best passages.
"""

import time

import psycopg

from eva_agent import llm
from eva_agent.agent.agent import ANSWER_SCHEMA, Answer
from eva_agent.config import load_companies, load_market, load_method
from eva_agent.extract.extractor import load_context
from eva_agent.gold import load_history
from eva_agent.ingest.store import search

SYSTEM = """You answer questions about companies' value creation using excerpts from annual
reports. Use only the excerpts and the values given here. If the answer is not in them, say
so. Cite the pages.

Method, if a calculation is needed (amounts in EUR millions, expenses as positive numbers):
- Effective tax rate t = income tax expense / profit before tax.
- Reported: NOPAT = EBIT x (1 - t); capital = total equity + financial debt (bonds, loans,
  commercial paper; current and non-current; excluding leases) + lease liabilities - cash and
  cash equivalents.
- Adjusted (the headline figures, unless "reported" is asked):
  1. Capital minus non-operating investments (equity investments, securities and time
     deposits whose income is below EBIT).
  2. A one-off result shown as its own line above EBIT (for example "Restructuring",
     "Additional ordinary result") is reversed: NOPAT + (-one-off) x (1 - t); capital + the
     after-tax one-off charges of 2024 up to the year.
  3. R&D is capitalized if it is at least {rd_share:.0%} of revenue: 3-year straight line.
     Asset at year end = R(t) + 2/3 R(t-1) + 1/3 R(t-2); amortization = (R(t-1) + R(t-2) +
     R(t-3)) / 3; NOPAT + (R(t) - amortization) x (1 - t); capital + the asset.
- Capital base = average of opening and closing capital (prior-year values are given below).
- ROIC = NOPAT / capital base. EVA = NOPAT - WACC x capital base.
- EVA Momentum = (EVA this year - EVA prior year) / prior-year revenue.
- Enterprise value = market cap + minorities + financial debt + leases - cash - non-operating
  investments. Future growth value = enterprise value - (adjusted capital at year end +
  EVA / WACC).
- Break-even margin: adjusted EBIT margin at which EVA = 0, i.e. WACC x capital base /
  (1 - t) / revenue.
- Scenarios change one input and keep the rest; revenue changes keep the margin.
- WACC: {wacc}

Prior-year values from earlier reports: {history}

Market values: {market}

Give percentages as numbers in percent (15.2 for 15.2 %)."""


def _history_text() -> str:
    return "; ".join(f"{g.company} {g.metric} {g.year} = {g.value:,.1f}" for g in load_history())


def _market_text() -> str:
    return "; ".join(
        f"{key} {year}: market cap {m.market_cap:,.0f}, minorities {m.non_controlling_interests:,.0f}"
        for key, c in load_companies().items()
        for year, m in c.market_values.items()
    )


def _system() -> str:
    return SYSTEM.format(
        rd_share=load_method().rd_materiality_share_of_revenue,
        wacc=_wacc_text(),
        history=_history_text(),
        market=_market_text(),
    )


def _wacc_text() -> str:
    m = load_market()
    parts = [
        (
            f"risk-free rate {m.risk_free_rate.value:.2%}, market risk premium "
            f"{m.market_risk_premium.value:.2%}; cost of equity = rf + relevered beta x MRP with "
            "beta_L = beta_U x (1 + (1 - t) x D/E); cost of debt = rf + credit spread; weights from "
            "the industry D/E"
        )
    ]
    for key, c in load_companies().items():
        w = c.wacc
        parts.append(
            f"{key}: unlevered beta {w.unlevered_beta.value}, industry D/E "
            f"{w.industry_debt_to_equity.value}, credit spread {w.credit_spread.value:.2%}"
        )
    return "; ".join(parts) + "."


def build_rag_request(
    question: str,
    companies: str | list[str],
    conn: psycopg.Connection,
    k: int = 8,
    with_statements: bool = True,
) -> tuple[str, str, list[int]]:
    """System prompt, user message and retrieved pages; shared by API and offline mode."""
    companies = [companies] if isinstance(companies, str) else companies
    blocks, pages = [], []
    for company in companies:
        if with_statements:
            ctx = load_context(conn, company)
            for number in sorted(ctx.statement_kind):
                blocks.append(
                    f'<statement company="{company}" page="{number}">\n'
                    f"{ctx.pages[number]}\n</statement>"
                )
                pages.append(number)
        for h in search(conn, company, question, k=k):
            blocks.append(f'<excerpt company="{company}" page="{h.page}">\n{h.content}\n</excerpt>')
            pages.append(h.page)
    user = "\n\n".join(blocks) + f"\n\nQuestion: {question}"
    return _system(), user, pages


def ask_rag(
    question: str, company: str | list[str], conn: psycopg.Connection, client=None, k: int = 8
) -> Answer:
    client = client or llm.make_client()
    usage = llm.Usage(model=llm.model())
    started = time.monotonic()
    system, user, pages = build_rag_request(question, company, conn, k)
    response = llm.create(
        client,
        usage,
        max_tokens=8000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
    )
    data = llm.response_json(response)
    return Answer(
        question=question,
        answer=data["answer"],
        value=data["value"],
        unit=data["unit"],
        pages=data["pages"],
        usage=usage,
        seconds=time.monotonic() - started,
        tool_calls=[{"tool": "retrieval", "pages": pages}],
    )
