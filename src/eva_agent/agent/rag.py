"""Plain RAG baseline: retrieve passages once, answer in one call, no tools.

It gets the same method description and assumptions as the agent's tools use, so the
comparison isolates one thing: does the model look up and calculate reliably by itself, or
does it need tools for that?
"""

import time

import psycopg

from eva_agent import llm
from eva_agent.agent.agent import ANSWER_SCHEMA, Answer
from eva_agent.config import load_companies, load_market
from eva_agent.ingest.store import search

SYSTEM = """You answer questions about companies' value creation using excerpts from annual
reports. Use only the excerpts. If the answer is not in them, say so. Cite the pages.

Method, if a calculation is needed:
- Effective tax rate = income tax expense / profit before tax.
- NOPAT = EBIT x (1 - effective tax rate).
- Invested capital = total equity + financial debt (bonds, loans, commercial paper; current and
  non-current) + lease liabilities - cash and cash equivalents.
- ROIC = NOPAT / average of opening and closing invested capital (for 2024: closing capital).
- EVA = NOPAT - WACC x that capital base.
- WACC: {wacc}

Amounts are in EUR millions. Give percentages as numbers in percent (15.2 for 15.2 %)."""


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
    question: str, company: str, conn: psycopg.Connection, k: int = 8
) -> tuple[str, str, list[int]]:
    """System prompt, user message and retrieved pages; shared by API and offline mode."""
    hits = search(conn, company, question, k=k)
    excerpts = "\n\n".join(f'<excerpt page="{h.page}">\n{h.content}\n</excerpt>' for h in hits)
    user = f"{excerpts}\n\nQuestion: {question}"
    return SYSTEM.format(wacc=_wacc_text()), user, [h.page for h in hits]


def ask_rag(
    question: str, company: str, conn: psycopg.Connection, client=None, k: int = 8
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
