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
    "non_operating_investments": "Non-operating investments",
    "one_off_result": "One-off result above EBIT",
}


def _m(x: float) -> str:
    return f"{x:,.0f}"


def _p(x: float) -> str:
    return f"{x * 100:.1f} %"


def _s(x: float) -> str:
    """Signed amount; tiny values print as 0 instead of -0."""
    return "0" if abs(x) < 0.5 else f"{x:+,.0f}"


def _bridge(analysis: CompanyAnalysis, company: CompanyConfig) -> list[str]:
    cur = analysis.years[0]
    life = company.adjustments.rd_useful_life_years
    rd = (
        f"R&D is {_p(analysis.rd_share_of_revenue)} of revenue, so it is capitalized and "
        f"amortized straight-line over {life} years."
        if analysis.rd_capitalized
        else (
            f"R&D is {_p(analysis.rd_share_of_revenue or 0)} of revenue, below the materiality "
            "threshold, so it stays an expense."
        )
    )
    lines = [
        f"## From reported to adjusted EVA ({cur.year})",
        "",
        "| Step | NOPAT | Capital | EVA |",
        "|---|---:|---:|---:|",
        (
            f"| Reported (EBIT after tax; equity + debt + leases − cash) | {_m(cur.reported.nopat)} "
            f"| {_m(cur.reported.invested_capital)} | {cur.reported.eva:+,.0f} |"
        ),
    ]
    for b in cur.bridge:
        lines.append(
            f"| {b.name} | {_s(b.nopat_change)} | {_s(b.capital_change)} | {_s(b.eva_change)} |"
        )
    lines += [
        f"| **Adjusted** | **{_m(cur.nopat)}** | **{_m(cur.capital_base)}** | **{cur.eva.eva:+,.0f}** |",
        "",
        (
            f"{rd} One-off result in {cur.year}: {_s(cur.one_off_result)}. "
            "See the methodology for each adjustment."
        ),
        "",
    ]
    return lines


def _market(analysis: CompanyAnalysis) -> list[str]:
    rows = [y for y in analysis.years if y.market]
    if not rows:
        return []
    head = " | ".join(str(y.year) for y in rows)
    lines = [
        "## What the market pays for",
        "",
        f"| | {head} |",
        "|---|" + "---:|" * len(rows),
    ]
    for label, get in [
        (
            "Enterprise value (market cap + minorities + debt + leases − cash − investments)",
            lambda m: _m(m.enterprise_value),
        ),
        ("− Adjusted capital (year end)", lambda m: _m(m.capital)),
        ("= Market value added (MVA)", lambda m: f"{m.mva:+,.0f}"),
        (
            "Value of current operations (capital + EVA / WACC)",
            lambda m: _m(m.current_operations_value),
        ),
        (
            "**Future growth value** (enterprise value − current operations)",
            lambda m: f"**{m.future_growth_value:+,.0f}**",
        ),
        ("Share of enterprise value that needs EVA growth", lambda m: _p(m.growth_share)),
    ]:
        lines.append(f"| {label} | " + " | ".join(get(y.market) for y in rows) + " |")
    lines += [
        "",
        (
            "A high future growth value means the share price already assumes EVA will rise; "
            "a negative one means the market values the business below what today's EVA "
            "would justify."
        ),
        "",
    ]
    return lines


def _own_roic(analysis: CompanyAnalysis, company: CompanyConfig) -> list[str]:
    r = company.reported_roic
    if r is None:
        return []
    years = [y for y in analysis.years if y.year in r.roic]
    lines = [
        f"## Reconciliation with {company.name}'s own ROIC",
        "",
        "| | " + " | ".join(str(y.year) for y in years) + " |",
        "|---|" + "---:|" * len(years),
        "| Company NOPAT | " + " | ".join(_m(r.nopat[y.year]) for y in years) + " |",
        "| This project, adjusted NOPAT | " + " | ".join(_m(y.nopat) for y in years) + " |",
        "| Company invested capital (year end) | "
        + " | ".join(_m(r.invested_capital[y.year]) for y in years)
        + " |",
        "| This project, adjusted capital (year end) | "
        + " | ".join(_m(y.invested_capital_closing) for y in years)
        + " |",
        "| **Company ROIC** | " + " | ".join(f"**{_p(r.roic[y.year])}**" for y in years) + " |",
        "| **This project, adjusted ROIC** | "
        + " | ".join(f"**{_p(y.eva.roic)}**" for y in years)
        + " |",
        "",
        f"Company definition (page {r.page}): {r.definition.strip()}",
        "",
    ]
    return lines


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
    momentum = analysis.momentum
    momentum_text = (
        f" EVA Momentum (change in EVA / prior-year revenue) is {momentum * 100:+.1f} %."
        if momentum is not None
        else ""
    )
    lines = [
        f"# {analysis.name}: value creation {cur.year}",
        "",
        f"*Source of inputs: {source_label}. EUR millions. Method: [methodology](../../docs/methodology.md).*",
        "",
        (
            f"**{analysis.name} {verdict} value in {cur.year}:** ROIC of {_p(cur.eva.roic)} against a WACC of "
            f"{_p(cur.wacc.wacc)}, a spread of {cur.eva.spread * 100:+.1f} pp and an EVA of {cur.eva.eva:+,.0f} "
            f"after adjustments (reported: {cur.reported.eva:+,.0f}).{momentum_text}"
        ),
        "",
        *[f"*Note: {n}*" for n in analysis.notes],
        "## ROIC vs WACC",
        "",
        f"| | {cur.year} | {prev.year} |",
        "|---|---:|---:|",
        f"| Revenue | {_m(cur.revenue)} | {_m(prev.revenue)} |",
        f"| EBIT margin | {_p(cur.ebit_margin)} | {_p(prev.ebit_margin)} |",
        f"| Effective tax rate | {_p(cur.tax_rate)} | {_p(prev.tax_rate)} |",
        f"| ROIC reported | {_p(cur.reported.roic)} | {_p(prev.reported.roic)} |",
        f"| NOPAT adjusted | {_m(cur.nopat)} | {_m(prev.nopat)} |",
        f"| Adjusted capital (year end) | {_m(cur.invested_capital_closing)} | {_m(prev.invested_capital_closing)} |",
        f"| Capital base for ROIC | {_m(cur.capital_base)} ({cur.capital_basis}) | {_m(prev.capital_base)} ({prev.capital_basis}) |",
        f"| **ROIC adjusted** | **{_p(cur.eva.roic)}** | **{_p(prev.eva.roic)}** |",
        f"| WACC | {_p(cur.wacc.wacc)} | {_p(prev.wacc.wacc)} |",
        f"| EVA reported | {cur.reported.eva:+,.0f} | {prev.reported.eva:+,.0f} |",
        f"| **EVA adjusted** | **{cur.eva.eva:+,.0f}** | **{prev.eva.eva:+,.0f}** |",
        "",
        f"## EVA in one line ({cur.year})",
        "",
        "| Step | Value |",
        "|---|---:|",
        f"| Adjusted EBIT | {_m(cur.adjusted_ebit)} |",
        f"| − Taxes at {_p(cur.tax_rate)} | {-(cur.adjusted_ebit - cur.nopat):,.0f} |",
        f"| = NOPAT | {_m(cur.nopat)} |",
        f"| − Capital charge ({_p(cur.wacc.wacc)} × {_m(cur.capital_base)}) | {-cur.eva.capital_charge:,.0f} |",
        f"| **= EVA** | **{cur.eva.eva:+,.0f}** |",
        "",
        *_bridge(analysis, company),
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
        *_market(analysis),
        *_own_roic(analysis, company),
        "## Inputs and where they come from",
        "",
        f"| Metric | {cur.year} | {prev.year} | Page | Quote ({cur.year}) |",
        "|---|---:|---:|---:|---|",
    ]
    for metric in load_metrics():
        a, b = evidence.get((metric, cur.year)), evidence.get((metric, prev.year))
        if metric == "one_off_result" and a is None and b is None:
            lines.append(f"| {LABELS[metric]} | 0 | 0 | – | no such line in the income statement |")
            continue
        if a is None or b is None:
            lines.append(f"| {LABELS[metric]} | – | – | – | not available |")
            continue
        quote = a[2].replace("|", "/")[:90]
        lines.append(f"| {LABELS[metric]} | {a[0]:,.1f} | {b[0]:,.1f} | {a[1]} | {quote} |")
    lines += [
        "",
        (
            "Every number above is either quoted from the report (page given) or calculated in "
            "`src/eva_agent/finance` from those quotes and the sourced assumptions. Opening "
            "balances for the prior year and R&D history come from earlier reports "
            "(`data/gold/history.csv`)."
        ),
        "",
    ]
    return "\n".join(lines)
