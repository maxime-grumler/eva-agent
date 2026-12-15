"""Deterministic finance calculations. No LLM code is allowed in this package."""

from eva_agent.finance.adjustments import RdAdjustment, capitalize_rd
from eva_agent.finance.core import (
    EvaResult,
    average_capital,
    calculate_eva,
    effective_tax_rate,
    invested_capital,
    nopat,
)
from eva_agent.finance.scenarios import BaseCase, Scenario, ScenarioResult, run_scenario
from eva_agent.finance.wacc import WaccResult, cost_of_equity, wacc

__all__ = [
    "BaseCase",
    "EvaResult",
    "RdAdjustment",
    "Scenario",
    "ScenarioResult",
    "WaccResult",
    "average_capital",
    "calculate_eva",
    "capitalize_rd",
    "cost_of_equity",
    "effective_tax_rate",
    "invested_capital",
    "nopat",
    "run_scenario",
    "wacc",
]
