"""Weighted average cost of capital with CAPM for the cost of equity."""

from dataclasses import dataclass


@dataclass(frozen=True)
class WaccResult:
    cost_of_equity: float
    cost_of_debt_after_tax: float
    wacc: float


def cost_of_equity(risk_free_rate: float, beta: float, market_risk_premium: float) -> float:
    """CAPM: r_e = r_f + beta x MRP."""
    return risk_free_rate + beta * market_risk_premium


def wacc(
    risk_free_rate: float,
    beta: float,
    market_risk_premium: float,
    cost_of_debt_pre_tax: float,
    debt_weight: float,
    tax_rate: float,
) -> WaccResult:
    """WACC = E/(D+E) x r_e + D/(D+E) x r_d x (1 - t). Rates as decimals."""
    if not 0 <= debt_weight <= 1:
        raise ValueError("debt_weight must be between 0 and 1")
    if not 0 <= tax_rate < 1:
        raise ValueError("tax_rate must be in [0, 1)")
    for name, rate in [
        ("risk_free_rate", risk_free_rate),
        ("market_risk_premium", market_risk_premium),
        ("cost_of_debt_pre_tax", cost_of_debt_pre_tax),
    ]:
        if not -0.05 < rate < 0.5:
            raise ValueError(f"{name} looks implausible ({rate}); rates are decimals, 0.03 = 3 %")
    r_e = cost_of_equity(risk_free_rate, beta, market_risk_premium)
    r_d = cost_of_debt_pre_tax * (1 - tax_rate)
    return WaccResult(
        cost_of_equity=r_e,
        cost_of_debt_after_tax=r_d,
        wacc=(1 - debt_weight) * r_e + debt_weight * r_d,
    )


def relever_beta(unlevered_beta: float, debt_to_equity: float, tax_rate: float) -> float:
    """Hamada: beta_L = beta_U x (1 + (1 - t) x D/E)."""
    if debt_to_equity < 0:
        raise ValueError("debt_to_equity must not be negative")
    return unlevered_beta * (1 + (1 - tax_rate) * debt_to_equity)


def wacc_from_industry(
    risk_free_rate: float,
    market_risk_premium: float,
    unlevered_beta: float,
    debt_to_equity: float,
    credit_spread: float,
    tax_rate: float,
) -> WaccResult:
    """WACC with an industry target capital structure.

    The unlevered industry beta is relevered at the industry D/E, the cost of debt is the
    risk-free rate plus the rating spread, and D/(D+E) follows from the same D/E.
    """
    beta = relever_beta(unlevered_beta, debt_to_equity, tax_rate)
    return wacc(
        risk_free_rate=risk_free_rate,
        beta=beta,
        market_risk_premium=market_risk_premium,
        cost_of_debt_pre_tax=risk_free_rate + credit_spread,
        debt_weight=debt_to_equity / (1 + debt_to_equity),
        tax_rate=tax_rate,
    )
