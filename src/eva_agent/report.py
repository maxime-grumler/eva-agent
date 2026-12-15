"""One-page value analysis in Markdown: ROIC vs WACC, EVA bridge, scenarios, sources."""

from eva_agent.analysis import CompanyAnalysis, scenarios
from eva_agent.config import CompanyConfig, MarketInputs, load_metrics

LABELS = {
    "revenue": "Revenue",
    "ebit": "EBIT (operating profit)",
    "profit_before_tax": "Profit before tax",
    "income_tax_expense": "Income tax expense",
    "rd_expense": "R&D expense",
    "total_assets": "Total assets",
    "total_equity": "Total equity",
    "financial_debt": "Financial debt",
    "lease_liabilities": "Lease liabilities",
    "cash": "Cash and cash equivalents",
}


def _m(x: float) -> str:
    return f"{x:,.0f}"


def _p(x: float) -> str:
    return f"{x * 100:.1f} %"


def _cross_check(company: CompanyConfig, wacc: float) -> list[str]:
    rates = company.impairment_test_rates
    if rates is None:
        return []
    basis = "after tax" if rates.basis == "after_tax" else "before tax"
    if rates.basis == "pre_tax":
        verdict = "Pre-tax rates are higher than an after-tax WACC by construction, so only the order of magnitude can be compared."
    elif rates.low <= wacc <= rates.high:
        verdict = "The WACC used here lies inside that range."
    else:
        side = "below" if wacc < rates.low else "above"
        verdict = (
            f"The WACC used here is {side} that range; see the methodology for why the two differ."
        )
    return [
        (
            f"**Cross-check.** {company.name}'s own goodwill impairment test used discount rates of "
            f"{_p(rates.low)} to {_p(rates.high)} {basis} (page {rates.page}). {verdict}"
        ),
        "",
    ]


def render_memo(
    analysis: CompanyAnalysis,
    company: CompanyConfig,
    market: MarketInputs,
    evidence: dict[tuple[str, int], tuple[float, int, str]],
    source_label: str,
) -> str:
    """`evidence` maps (metric, year) to (value, page, quote)."""
    cur, prev = analysis.years[0], analysis.years[1]
    verdict = "creates" if cur.eva.eva > 0 else "destroys"
    lines = [
        f"# {analysis.name}: value creation {cur.year}",
        "",
        f"*Source of inputs: {source_label}. EUR millions. Method: [methodology](../../docs/methodology.md).*",
        "",
        (
            f"**{analysis.name} {verdict} value in {cur.year}:** ROIC of {_p(cur.eva.roic)} against a WACC of "
            f"{_p(cur.wacc.wacc)}, a spread of {cur.eva.spread * 100:+.1f} pp and an EVA of {cur.eva.eva:+,.0f}."
        ),
        "",
        "## ROIC vs WACC",
        "",
        f"| | {cur.year} | {prev.year} |",
        "|---|---:|---:|",
        f"| Revenue | {_m(cur.revenue)} | {_m(prev.revenue)} |",
        f"| EBIT margin | {_p(cur.ebit_margin)} | {_p(prev.ebit_margin)} |",
        f"| Effective tax rate | {_p(cur.tax_rate)} | {_p(prev.tax_rate)} |",
        f"| NOPAT | {_m(cur.nopat)} | {_m(prev.nopat)} |",
        f"| Invested capital (year end) | {_m(cur.invested_capital_closing)} | {_m(prev.invested_capital_closing)} |",
        f"| Capital base for ROIC | {_m(cur.capital_base)} ({cur.capital_basis}) | {_m(prev.capital_base)} ({prev.capital_basis}) |",
        f"| ROIC | {_p(cur.eva.roic)} | {_p(prev.eva.roic)} |",
        f"| WACC | {_p(cur.wacc.wacc)} | {_p(prev.wacc.wacc)} |",
        f"| **EVA** | **{cur.eva.eva:+,.0f}** | **{prev.eva.eva:+,.0f}** |",
        "",
        f"## EVA bridge {cur.year}",
        "",
        "| Step | Value |",
        "|---|---:|",
        f"| EBIT | {_m(cur.ebit)} |",
        f"| − Taxes at {_p(cur.tax_rate)} | {-(cur.ebit - cur.nopat):,.0f} |",
        f"| = NOPAT | {_m(cur.nopat)} |",
        f"| − Capital charge ({_p(cur.wacc.wacc)} × {_m(cur.capital_base)}) | {-cur.eva.capital_charge:,.0f} |",
        f"| **= EVA** | **{cur.eva.eva:+,.0f}** |",
        "",
        f"## What moves EVA ({cur.year} base)",
        "",
        "| Scenario | EVA change |",
        "|---|---:|",
        *[f"| {name} | {delta:+,.0f} |" for name, delta in scenarios(cur).items()],
        "",
        "## WACC build-up",
        "",
        "| Input | Value | Source |",
        "|---|---:|---|",
        f"| Risk-free rate | {_p(market.risk_free_rate.value)} | {market.risk_free_rate.source.strip()} |",
        f"| Market risk premium | {_p(market.market_risk_premium.value)} | {market.market_risk_premium.source.strip()} |",
        f"| Unlevered beta | {company.wacc.unlevered_beta.value:.2f} | {company.wacc.unlevered_beta.source.strip()} |",
        f"| Relevered beta ({cur.year}) | {cur.beta:.2f} | Hamada, industry D/E {company.wacc.industry_debt_to_equity.value:.2f} |",
        f"| Cost of equity | {_p(cur.wacc.cost_of_equity)} | CAPM |",
        f"| Cost of debt after tax | {_p(cur.wacc.cost_of_debt_after_tax)} | Credit spread {_p(company.wacc.credit_spread.value)}: {company.wacc.credit_spread.source.strip()} |",
        "",
        *_cross_check(company, cur.wacc.wacc),
        "## Inputs and where they come from",
        "",
        f"| Metric | {cur.year} | {prev.year} | Page | Quote ({cur.year}) |",
        "|---|---:|---:|---:|---|",
    ]
    for metric in load_metrics():
        a, b = evidence.get((metric, cur.year)), evidence.get((metric, prev.year))
        if a is None or b is None:
            lines.append(f"| {LABELS[metric]} | – | – | – | not available |")
            continue
        quote = a[2].replace("|", "/")[:90]
        lines.append(f"| {LABELS[metric]} | {a[0]:,.1f} | {b[0]:,.1f} | {a[1]} | {quote} |")
    lines += [
        "",
        (
            "Every number above is either quoted from the report (page given) or calculated in "
            "`src/eva_agent/finance` from those quotes and the sourced assumptions."
        ),
        "",
    ]
    return "\n".join(lines)
