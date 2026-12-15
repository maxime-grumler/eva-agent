"""Core value metrics: NOPAT, invested capital, ROIC and EVA.

Conventions (see docs/methodology.md):
- All amounts are in the same currency and scale (for example EUR millions).
- Rates are decimals: 0.25 means 25 %.
- Expenses are passed as positive numbers (income tax expense of 500 is 500, not -500).
- Invested capital uses the financing view:
  equity + financial debt + lease liabilities - cash.
"""

from dataclasses import dataclass


def _check_rate(name: str, value: float, low: float = 0.0, high: float = 1.0) -> None:
    if not low <= value < high:
        raise ValueError(f"{name} must be in [{low}, {high}), got {value}")


def effective_tax_rate(income_tax_expense: float, profit_before_tax: float) -> float:
    """Income tax expense divided by profit before tax.

    Undefined for a pre-tax loss, so that case raises instead of returning a misleading rate.
    """
    if profit_before_tax <= 0:
        raise ValueError("effective tax rate is undefined for profit before tax <= 0")
    rate = income_tax_expense / profit_before_tax
    _check_rate("effective tax rate", rate)
    return rate


def nopat(ebit: float, tax_rate: float) -> float:
    """Net operating profit after taxes: EBIT taxed as if the company had no debt."""
    _check_rate("tax_rate", tax_rate)
    return ebit * (1 - tax_rate)


def invested_capital(
    equity: float,
    financial_debt: float,
    lease_liabilities: float,
    cash: float,
    operating_cash: float = 0.0,
) -> float:
    """Invested capital, financing view.

    Cash is treated as excess cash and deducted, except for an optional amount of cash
    that the business needs to operate (`operating_cash`), which stays in the capital base.
    """
    if operating_cash < 0 or operating_cash > cash:
        raise ValueError("operating_cash must be between 0 and cash")
    excess_cash = cash - operating_cash
    return equity + financial_debt + lease_liabilities - excess_cash


def average_capital(opening: float, closing: float) -> float:
    """Average of opening and closing capital, to match a full year of NOPAT."""
    return (opening + closing) / 2


@dataclass(frozen=True)
class EvaResult:
    nopat: float
    invested_capital: float
    wacc: float
    roic: float
    spread: float
    capital_charge: float
    eva: float


def calculate_eva(nopat_value: float, invested_capital_value: float, wacc: float) -> EvaResult:
    """EVA = NOPAT - WACC x invested capital, which equals (ROIC - WACC) x invested capital."""
    _check_rate("wacc", wacc)
    if invested_capital_value <= 0:
        raise ValueError("invested capital must be positive to compute ROIC")
    roic = nopat_value / invested_capital_value
    capital_charge = wacc * invested_capital_value
    return EvaResult(
        nopat=nopat_value,
        invested_capital=invested_capital_value,
        wacc=wacc,
        roic=roic,
        spread=roic - wacc,
        capital_charge=capital_charge,
        eva=nopat_value - capital_charge,
    )
