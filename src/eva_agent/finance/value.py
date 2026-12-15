"""Market view and growth view of EVA (Stewart): MVA, value of current operations, future
growth value, and EVA Momentum. Plain arithmetic, no LLM."""

from dataclasses import dataclass


def enterprise_value(
    market_cap: float,
    non_controlling_interests: float,
    financial_debt: float,
    lease_liabilities: float,
    excess_cash: float,
    non_operating_investments: float,
) -> float:
    """Market value of the operations, on the same perimeter as invested capital.

    Equity at market value, minorities at book value, debt and leases at book value. Excess
    cash and non-operating investments are deducted, because invested capital excludes them.
    """
    return (
        market_cap
        + non_controlling_interests
        + financial_debt
        + lease_liabilities
        - excess_cash
        - non_operating_investments
    )


@dataclass(frozen=True)
class MarketView:
    enterprise_value: float
    capital: float
    mva: float
    """Market value added: enterprise value minus the capital invested."""
    current_operations_value: float
    """Capital plus today's EVA as a perpetuity: what the business is worth with no growth."""
    future_growth_value: float
    """The rest of the enterprise value: what the market pays for EVA growth."""

    @property
    def growth_share(self) -> float:
        return self.future_growth_value / self.enterprise_value


def market_view(enterprise_value_: float, capital: float, eva: float, wacc: float) -> MarketView:
    if wacc <= 0:
        raise ValueError("wacc must be positive")
    cov = capital + eva / wacc
    return MarketView(
        enterprise_value=enterprise_value_,
        capital=capital,
        mva=enterprise_value_ - capital,
        current_operations_value=cov,
        future_growth_value=enterprise_value_ - cov,
    )


def eva_momentum(eva: float, eva_prior: float, revenue_prior: float) -> float:
    """Change in EVA divided by prior-year revenue (Stewart 2009)."""
    if revenue_prior <= 0:
        raise ValueError("prior-year revenue must be positive")
    return (eva - eva_prior) / revenue_prior
