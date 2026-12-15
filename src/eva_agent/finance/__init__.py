"""Deterministic finance calculations. No LLM code is allowed in this package."""

from eva_agent.finance.adjustments import RdAdjustment, capitalize_rd, rd_asset
from eva_agent.finance.core import (
    EvaResult,
    average_capital,
    calculate_eva,
    effective_tax_rate,
    invested_capital,
    nopat,
)
from eva_agent.finance.scenarios import (
    BaseCase,
    Scenario,
    ScenarioResult,
    breakeven_ebit_margin,
    run_scenario,
)
from eva_agent.finance.value import MarketView, enterprise_value, eva_momentum, market_view
from eva_agent.finance.wacc import WaccResult, cost_of_equity, wacc

__all__ = [
    "BaseCase",
    "EvaResult",
    "MarketView",
    "RdAdjustment",
    "Scenario",
    "ScenarioResult",
    "WaccResult",
    "average_capital",
    "breakeven_ebit_margin",
    "calculate_eva",
    "capitalize_rd",
    "cost_of_equity",
    "effective_tax_rate",
    "enterprise_value",
    "eva_momentum",
    "invested_capital",
    "market_view",
    "nopat",
    "rd_asset",
    "run_scenario",
    "wacc",
]
