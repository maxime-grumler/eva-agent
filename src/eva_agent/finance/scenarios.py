"""What-if scenarios on top of a base case, for questions like
"what happens to EVA with one percentage point more EBIT margin?"."""

from dataclasses import dataclass

from eva_agent.finance.core import EvaResult, calculate_eva, nopat


@dataclass(frozen=True)
class BaseCase:
    revenue: float
    ebit: float
    tax_rate: float
    invested_capital: float
    wacc: float


@dataclass(frozen=True)
class Scenario:
    """Changes to the base case. Units are in the field names: pp = percentage points."""

    revenue_change_pct: float = 0.0
    ebit_margin_change_pp: float = 0.0
    invested_capital_change_pct: float = 0.0
    wacc_change_pp: float = 0.0


@dataclass(frozen=True)
class ScenarioResult:
    base: EvaResult
    scenario: EvaResult
    eva_change: float


def _evaluate(case: BaseCase) -> EvaResult:
    return calculate_eva(nopat(case.ebit, case.tax_rate), case.invested_capital, case.wacc)


def run_scenario(base: BaseCase, scenario: Scenario) -> ScenarioResult:
    if base.revenue <= 0:
        raise ValueError("revenue must be positive")
    margin = base.ebit / base.revenue + scenario.ebit_margin_change_pp / 100
    revenue = base.revenue * (1 + scenario.revenue_change_pct / 100)
    changed = BaseCase(
        revenue=revenue,
        ebit=revenue * margin,
        tax_rate=base.tax_rate,
        invested_capital=base.invested_capital * (1 + scenario.invested_capital_change_pct / 100),
        wacc=base.wacc + scenario.wacc_change_pp / 100,
    )
    base_result = _evaluate(base)
    scenario_result = _evaluate(changed)
    return ScenarioResult(
        base=base_result,
        scenario=scenario_result,
        eva_change=scenario_result.eva - base_result.eva,
    )


def breakeven_ebit_margin(base: BaseCase) -> float:
    """EBIT margin at which EVA is zero, with revenue, tax, capital and WACC unchanged."""
    if base.revenue <= 0:
        raise ValueError("revenue must be positive")
    return base.wacc * base.invested_capital / (1 - base.tax_rate) / base.revenue
