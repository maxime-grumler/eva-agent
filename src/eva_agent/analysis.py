"""From extracted metrics to ROIC and EVA per year. Plain Python, no LLM.

Input is a table metric -> year -> value (EUR millions, expenses positive), whether it comes
from the LLM extraction or from the gold file, plus older values from earlier reports
(data/gold/history.csv) for opening balances and R&D history.

Each year is calculated twice and the difference is shown step by step:

1. Reported EVA: NOPAT = EBIT x (1 - tax rate); capital = equity + debt + leases - cash.
2. Adjusted EVA, after three adjustments in the spirit of Stern Stewart:
   - non-operating investments leave the capital base (their income is below EBIT),
   - one-off results shown as a separate line above EBIT are normalized: added back to NOPAT
     after tax and kept in capital, so the money spent is still charged for,
   - material R&D is capitalized and amortized instead of expensed.
"""

from dataclasses import dataclass, field

from eva_agent.config import CompanyConfig, MarketInputs, Method
from eva_agent.finance import (
    BaseCase,
    EvaResult,
    MarketView,
    RdAdjustment,
    Scenario,
    average_capital,
    calculate_eva,
    capitalize_rd,
    effective_tax_rate,
    enterprise_value,
    eva_momentum,
    invested_capital,
    market_view,
    nopat,
    rd_asset,
    run_scenario,
)
from eva_agent.finance.wacc import WaccResult, relever_beta, wacc_from_industry
from eva_agent.gold import history_metrics

Metrics = dict[str, dict[int, float]]

REQUIRED = [
    "revenue",
    "ebit",
    "profit_before_tax",
    "income_tax_expense",
    "total_equity",
    "financial_debt",
    "lease_liabilities",
    "cash",
    "non_operating_investments",
]


# Metrics a report may legitimately not have. They count as zero only if the source confirms
# that the report has no such line; a value that was rejected or lost stops the calculation.
OPTIONAL = ["one_off_result", "rd_expense"]


class MissingMetricError(KeyError):
    def __str__(self) -> str:
        return str(self.args[0])


def _get(metrics: Metrics, name: str, year: int) -> float:
    try:
        return metrics[name][year]
    except KeyError:
        raise MissingMetricError(f"{name} {year} is missing; cannot calculate") from None


def _merge(current: Metrics, history: Metrics) -> Metrics:
    """Values of the current report win; history fills older years only."""
    merged = {k: dict(v) for k, v in history.items()}
    for metric, years in current.items():
        merged.setdefault(metric, {}).update(years)
    return merged


@dataclass(frozen=True)
class BridgeStep:
    name: str
    nopat_change: float
    capital_change: float
    eva_change: float


@dataclass(frozen=True)
class YearAnalysis:
    year: int
    revenue: float
    ebit: float
    ebit_margin: float
    tax_rate: float
    adjusted_ebit: float
    """EBIT plus the one-off and R&D add-backs, before tax."""
    nopat: float
    invested_capital_closing: float
    """Adjusted capital at the end of the year."""
    reported_capital_closing: float
    """Equity + financial debt + leases - excess cash at the end of the year."""
    capital_base: float
    """Adjusted capital the year is charged for (average of opening and closing if possible)."""
    capital_basis: str
    """'average' (opening and closing) or 'closing' when no opening balance is available."""
    beta: float
    wacc: WaccResult
    eva: EvaResult
    """Adjusted EVA. The headline figure."""
    reported: EvaResult
    """EVA before adjustments, on the same capital basis."""
    bridge: list[BridgeStep]
    rd: RdAdjustment | None
    one_off_result: float
    market: MarketView | None = None


@dataclass(frozen=True)
class CompanyAnalysis:
    company: str
    name: str
    years: list[YearAnalysis]
    rd_capitalized: bool
    rd_share_of_revenue: float | None
    notes: list[str] = field(default_factory=list)

    def year(self, year: int) -> YearAnalysis:
        for y in self.years:
            if y.year == year:
                return y
        available = ", ".join(str(y.year) for y in self.years)
        raise ValueError(
            f"fiscal year {year} is not analyzed for {self.name}; available: {available}"
        )

    @property
    def momentum(self) -> float | None:
        """Adjusted EVA Momentum of the latest year, if the year before is analyzed too."""
        latest, *rest = self.years
        prior = next((y for y in rest if y.year == latest.year - 1), None)
        if prior is None:
            return None
        return eva_momentum(latest.eva.eva, prior.eva.eva, prior.revenue)

    @property
    def reported_momentum(self) -> float | None:
        latest, *rest = self.years
        prior = next((y for y in rest if y.year == latest.year - 1), None)
        if prior is None:
            return None
        return eva_momentum(latest.reported.eva, prior.reported.eva, prior.revenue)


def closing_capital(metrics: Metrics, year: int, operating_cash: float = 0.0) -> float:
    """Reported capital: equity + financial debt + leases - excess cash."""
    return invested_capital(
        equity=_get(metrics, "total_equity", year),
        financial_debt=_get(metrics, "financial_debt", year),
        lease_liabilities=_get(metrics, "lease_liabilities", year),
        cash=_get(metrics, "cash", year),
        operating_cash=operating_cash,
    )


def _has_balance(metrics: Metrics, year: int) -> bool:
    names = ["revenue", "total_equity", "financial_debt", "lease_liabilities", "cash"]
    return all(year in metrics.get(n, {}) for n in names + ["non_operating_investments"])


def _rd_history(metrics: Metrics, year: int, n: int) -> list[float] | None:
    """R&D of the n+1 years up to `year`, oldest first, or None if any year is missing."""
    rd = metrics.get("rd_expense", {})
    years = range(year - n, year + 1)
    return [rd[y] for y in years] if all(y in rd for y in years) else None


def _check_optional(
    metrics: Metrics, name: str, years: list[int], absent: set[tuple[str, int]]
) -> bool:
    """True if the metric has a value for every year, False if the report has no such line.

    Anything in between (a value was rejected by validation, or the line was found for one year
    only) is an error, because treating it as zero would silently change EVA."""
    present = [y for y in years if y in metrics.get(name, {})]
    if len(present) == len(years):
        return True
    if not present and all((name, y) in absent for y in years):
        return False
    missing = ", ".join(str(y) for y in years if y not in present)
    raise MissingMetricError(
        f"{name} {missing} is missing and not confirmed as absent from the report; cannot calculate"
    )


def analyze(
    key: str,
    company: CompanyConfig,
    market: MarketInputs,
    metrics: Metrics,
    history: Metrics | None = None,
    method: Method | None = None,
    absent: set[tuple[str, int]] | None = None,
) -> CompanyAnalysis:
    """`absent`: (metric, year) pairs the source looked for and confirmed the report lacks."""
    rf = market.risk_free_rate.require("risk_free_rate")
    mrp = market.market_risk_premium.require("market_risk_premium")
    beta_u = company.wacc.unlevered_beta.require("unlevered_beta")
    de = company.wacc.industry_debt_to_equity.require("industry_debt_to_equity")
    spread = company.wacc.credit_spread.require("credit_spread")
    cash_share = company.adjustments.operating_cash_share_of_revenue
    life = company.adjustments.rd_useful_life_years
    method = method or Method()
    data = _merge(metrics, history_metrics(key) if history is None else history)

    years_sorted = sorted(company.fiscal_years)
    first = years_sorted[0]
    latest = years_sorted[-1]
    notes: list[str] = []

    has_one_off = _check_optional(data, "one_off_result", years_sorted, absent or set())
    if not has_one_off:
        notes.append("No separate one-off line above EBIT was found; counted as 0.")
    has_rd = _check_optional(data, "rd_expense", years_sorted, absent or set())
    if not has_rd:
        notes.append("No R&D expense was found in the report; nothing is capitalized.")

    # R&D is capitalized only if material in the latest year and the history is complete.
    rd_share = None
    if has_rd:
        rd_share = data["rd_expense"][latest] / _get(data, "revenue", latest)
    rd_on = rd_share is not None and rd_share >= method.rd_materiality_share_of_revenue
    if rd_on and any(_rd_history(data, y, life) is None for y in years_sorted):
        notes.append("R&D is material but the history is incomplete; not capitalized.")
        rd_on = False

    def tax_rate(year: int) -> float:
        return effective_tax_rate(
            _get(data, "income_tax_expense", year), _get(data, "profit_before_tax", year)
        )

    def one_off(year: int) -> float:
        return _get(data, "one_off_result", year) if has_one_off else 0.0

    def excess_cash(year: int) -> float:
        cash = _get(data, "cash", year)
        return cash - min(cash_share * _get(data, "revenue", year), cash)

    def reported_capital(year: int) -> float:
        cash = _get(data, "cash", year)
        return closing_capital(data, year, cash - excess_cash(year))

    def one_off_capital(year: int) -> float:
        """After-tax one-off charges since the first analyzed year, kept in capital."""
        return sum(-one_off(y) * (1 - tax_rate(y)) for y in years_sorted if y <= year)

    def rd_capital(year: int) -> float:
        if not rd_on:
            return 0.0
        rd = data["rd_expense"]
        return rd_asset([rd[y] for y in range(year - life + 1, year + 1)], life)

    def capitals(year: int) -> tuple[float, float, float, float]:
        """Reported capital, non-operating investments, one-off capital, R&D capital."""
        return (
            reported_capital(year),
            _get(data, "non_operating_investments", year),
            one_off_capital(year) if year >= first else 0.0,
            rd_capital(year),
        )

    w_years = []
    for year in sorted(company.fiscal_years, reverse=True):
        revenue = _get(data, "revenue", year)
        ebit = _get(data, "ebit", year)
        tax = tax_rate(year)
        w = wacc_from_industry(rf, mrp, beta_u, de, spread, tax)

        closing = capitals(year)
        if _has_balance(data, year - 1):
            opening = capitals(year - 1)
            parts = [average_capital(o, c) for o, c in zip(opening, closing, strict=True)]
            basis = "average"
        else:
            parts = list(closing)
            basis = "closing"
        reported_base, nonop, one_off_cap, rd_cap = parts

        rd_adj = capitalize_rd(_rd_history(data, year, life), life) if rd_on else None
        steps_input = [
            ("Non-operating investments out of capital", 0.0, -nonop),
            ("One-off result normalized", -one_off(year) * (1 - tax), one_off_cap),
            (
                "R&D capitalized",
                rd_adj.pre_tax_addback * (1 - tax) if rd_adj else 0.0,
                rd_cap,
            ),
        ]
        reported_nopat = nopat(ebit, tax)
        reported = calculate_eva(reported_nopat, reported_base, w.wacc)
        n, c = reported_nopat, reported_base
        bridge = []
        for name, dn, dc in steps_input:
            before = n - w.wacc * c
            n, c = n + dn, c + dc
            bridge.append(BridgeStep(name, dn, dc, (n - w.wacc * c) - before))
        adjusted = calculate_eva(n, c, w.wacc)

        closing_adjusted = closing[0] - closing[1] + closing[2] + closing[3]
        mv = None
        if year in company.market_values:
            m = company.market_values[year]
            ev = enterprise_value(
                m.market_cap,
                m.non_controlling_interests,
                _get(data, "financial_debt", year),
                _get(data, "lease_liabilities", year),
                excess_cash(year),
                _get(data, "non_operating_investments", year),
            )
            mv = market_view(ev, closing_adjusted, adjusted.eva, w.wacc)

        w_years.append(
            YearAnalysis(
                year=year,
                revenue=revenue,
                ebit=ebit,
                ebit_margin=ebit / revenue,
                tax_rate=tax,
                adjusted_ebit=ebit - one_off(year) + (rd_adj.pre_tax_addback if rd_adj else 0.0),
                nopat=n,
                invested_capital_closing=closing_adjusted,
                reported_capital_closing=closing[0],
                capital_base=c,
                capital_basis=basis,
                beta=relever_beta(beta_u, de, tax),
                wacc=w,
                eva=adjusted,
                reported=reported,
                bridge=bridge,
                rd=rd_adj,
                one_off_result=one_off(year),
                market=mv,
            )
        )
    return CompanyAnalysis(
        company=key,
        name=company.name,
        years=w_years,
        rd_capitalized=rd_on,
        rd_share_of_revenue=rd_share,
        notes=notes,
    )


STANDARD_SCENARIOS = {
    "EBIT margin +1 pp": Scenario(ebit_margin_change_pp=1),
    "Revenue +10 %, capital unchanged": Scenario(revenue_change_pct=10),
    "Revenue +10 %, capital +10 %": Scenario(revenue_change_pct=10, invested_capital_change_pct=10),
    "Invested capital -10 %": Scenario(invested_capital_change_pct=-10),
    "WACC +1 pp": Scenario(wacc_change_pp=1),
}


def base_case(year: YearAnalysis) -> BaseCase:
    """The adjusted figures, so that scenario results start from the adjusted EVA."""
    return BaseCase(
        revenue=year.revenue,
        ebit=year.adjusted_ebit,
        tax_rate=year.tax_rate,
        invested_capital=year.capital_base,
        wacc=year.wacc.wacc,
    )


def scenarios(year: YearAnalysis, items: dict[str, Scenario] | None = None) -> dict[str, float]:
    """EVA change per scenario, in EUR millions."""
    return {
        name: run_scenario(base_case(year), scenario).eva_change
        for name, scenario in (items or STANDARD_SCENARIOS).items()
    }
