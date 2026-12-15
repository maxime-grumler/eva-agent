"""Optional EVA adjustments.

R&D capitalization: accounting expenses most R&D immediately. The EVA view treats it as an
investment, so it is added back to profit and built up as an asset that is amortized over
its useful life. This raises invested capital and, for a growing R&D budget, NOPAT.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RdAdjustment:
    rd_asset: float
    """Capitalized R&D at the end of the current year (added to invested capital)."""
    amortization: float
    """Amortization of past R&D in the current year."""
    pre_tax_addback: float
    """Current R&D expense minus amortization (added to EBIT before tax)."""


def capitalize_rd(rd_expenses: list[float], useful_life_years: int) -> RdAdjustment:
    """Straight-line capitalization of R&D.

    `rd_expenses` is ordered oldest to newest; the last value is the current year.
    Amortization starts in the year after the spending. So by the end of the current year,
    spending from k years ago is amortized k times and (N - k) / N of it remains.

    Needs N + 1 years of history: N years for the current amortization plus the current year.
    Too little history raises an error rather than silently understating the asset.
    """
    n = useful_life_years
    if n < 1:
        raise ValueError("useful_life_years must be at least 1")
    if len(rd_expenses) < n + 1:
        raise ValueError(f"need {n + 1} years of R&D expenses for a {n}-year life")
    if any(x < 0 for x in rd_expenses):
        raise ValueError("R&D expenses must be positive amounts")

    newest_first = rd_expenses[::-1]
    rd_asset = sum(newest_first[k] * (n - k) / n for k in range(n))
    amortization = sum(newest_first[k] / n for k in range(1, n + 1))
    return RdAdjustment(
        rd_asset=rd_asset,
        amortization=amortization,
        pre_tax_addback=newest_first[0] - amortization,
    )


def rd_asset(rd_expenses: list[float], useful_life_years: int) -> float:
    """Capitalized R&D at the end of the last year. Needs N years of history (no amortization)."""
    n = useful_life_years
    if len(rd_expenses) < n:
        raise ValueError(f"need {n} years of R&D expenses for a {n}-year life")
    newest_first = rd_expenses[::-1]
    return sum(newest_first[k] * (n - k) / n for k in range(n))
