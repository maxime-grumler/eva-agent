"""From 10 extracted metrics to ROIC and EVA per year. Plain Python, no LLM.

Input is a table metric -> year -> value (EUR millions, expenses positive), whether it comes
from the LLM extraction or from the gold file. Everything else is calculated here.
"""

from dataclasses import dataclass

from eva_agent.config import CompanyConfig, MarketInputs
from eva_agent.finance import (
    BaseCase,
    EvaResult,
    Scenario,
    average_capital,
    calculate_eva,
    effective_tax_rate,
    invested_capital,
    nopat,
    run_scenario,
)
from eva_agent.finance.wacc import WaccResult, relever_beta, wacc_from_industry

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
]


class MissingMetricError(KeyError):
    pass


def _get(metrics: Metrics, name: str, year: int) -> float:
    try:
        return metrics[name][year]
    except KeyError:
        raise MissingMetricError(f"{name} {year} is missing; cannot calculate") from None


@dataclass(frozen=True)
class YearAnalysis:
    year: int
    revenue: float
    ebit: float
    ebit_margin: float
    tax_rate: float
    nopat: float
    invested_capital_closing: float
    capital_base: float
    capital_basis: str
    """'average' (opening and closing) or 'closing' when no opening balance is available."""
    beta: float
    wacc: WaccResult
    eva: EvaResult


@dataclass(frozen=True)
class CompanyAnalysis:
    company: str
    name: str
    years: list[YearAnalysis]

    def year(self, year: int) -> YearAnalysis:
        return next(y for y in self.years if y.year == year)


def closing_capital(metrics: Metrics, year: int, operating_cash: float = 0.0) -> float:
    return invested_capital(
        equity=_get(metrics, "total_equity", year),
        financial_debt=_get(metrics, "financial_debt", year),
        lease_liabilities=_get(metrics, "lease_liabilities", year),
        cash=_get(metrics, "cash", year),
        operating_cash=operating_cash,
    )


def analyze(
    key: str, company: CompanyConfig, market: MarketInputs, metrics: Metrics
) -> CompanyAnalysis:
    rf = market.risk_free_rate.require("risk_free_rate")
    mrp = market.market_risk_premium.require("market_risk_premium")
    beta_u = company.wacc.unlevered_beta.require("unlevered_beta")
    de = company.wacc.industry_debt_to_equity.require("industry_debt_to_equity")
    spread = company.wacc.credit_spread.require("credit_spread")
    cash_share = company.adjustments.operating_cash_share_of_revenue

    years = []
    for year in sorted(company.fiscal_years, reverse=True):
        revenue = _get(metrics, "revenue", year)
        ebit = _get(metrics, "ebit", year)
        tax = effective_tax_rate(
            _get(metrics, "income_tax_expense", year), _get(metrics, "profit_before_tax", year)
        )
        op_cash = min(cash_share * revenue, _get(metrics, "cash", year))
        closing = closing_capital(metrics, year, op_cash)
        if year - 1 in company.fiscal_years:
            prev_cash = min(
                cash_share * _get(metrics, "revenue", year - 1), _get(metrics, "cash", year - 1)
            )
            base, basis = (
                average_capital(closing_capital(metrics, year - 1, prev_cash), closing),
                "average",
            )
        else:
            base, basis = closing, "closing"
        w = wacc_from_industry(rf, mrp, beta_u, de, spread, tax)
        n = nopat(ebit, tax)
        years.append(
            YearAnalysis(
                year=year,
                revenue=revenue,
                ebit=ebit,
                ebit_margin=ebit / revenue,
                tax_rate=tax,
                nopat=n,
                invested_capital_closing=closing,
                capital_base=base,
                capital_basis=basis,
                beta=relever_beta(beta_u, de, tax),
                wacc=w,
                eva=calculate_eva(n, base, w.wacc),
            )
        )
    return CompanyAnalysis(company=key, name=company.name, years=years)


STANDARD_SCENARIOS = {
    "EBIT margin +1 pp": Scenario(ebit_margin_change_pp=1),
    "Revenue +10 % at constant margin": Scenario(revenue_change_pct=10),
    "Invested capital -10 %": Scenario(invested_capital_change_pct=-10),
    "WACC +1 pp": Scenario(wacc_change_pp=1),
}


def base_case(year: YearAnalysis) -> BaseCase:
    return BaseCase(
        revenue=year.revenue,
        ebit=year.ebit,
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
