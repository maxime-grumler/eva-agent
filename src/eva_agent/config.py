"""Load and validate config/assumptions.yaml and config/metrics.yaml."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


class UnsourcedAssumptionError(ValueError):
    """Raised when a calculation needs an assumption that has no value or no source."""


class SourcedValue(BaseModel):
    value: float | None = None
    source: str | None = None
    note: str | None = None

    def require(self, name: str) -> float:
        """Return the value, or refuse if it is missing or has no source."""
        if self.value is None or not (self.source and self.source.strip()):
            raise UnsourcedAssumptionError(
                f"assumption '{name}' needs both a value and a source in config/assumptions.yaml"
            )
        return self.value


class MarketInputs(BaseModel):
    risk_free_rate: SourcedValue
    market_risk_premium: SourcedValue


class WaccInputs(BaseModel):
    """Company inputs. Cost of equity uses CAPM with a relevered industry beta; cost of debt
    is the risk-free rate plus a rating-based spread; weights follow the industry D/E."""

    unlevered_beta: SourcedValue
    industry_debt_to_equity: SourcedValue
    credit_spread: SourcedValue

    def missing(self) -> list[str]:
        """Names of inputs that cannot be used yet."""
        return [
            name
            for name, item in self
            if item.value is None or not (item.source and item.source.strip())
        ]


class Adjustments(BaseModel):
    rd_useful_life_years: int = Field(3, ge=1)
    """Straight-line life for capitalized R&D. Only used when R&D is material (see `Method`)."""
    operating_cash_share_of_revenue: float = Field(0.0, ge=0, lt=1)


class Method(BaseModel):
    """Rules that apply to every company."""

    rd_materiality_share_of_revenue: float = Field(0.02, ge=0, lt=1)
    """R&D is capitalized only when it is at least this share of revenue."""


class MarketYear(BaseModel):
    """Market value of equity at the balance sheet date, and minority interests at book value."""

    market_cap: float
    non_controlling_interests: float
    page: int
    source: str


class ReportedRoic(BaseModel):
    """The company's own ROIC as published, for a reconciliation with this project's figure."""

    roic: dict[int, float]
    nopat: dict[int, float]
    invested_capital: dict[int, float]
    page: int
    definition: str


class ImpairmentTestRates(BaseModel):
    """Discount rates the company used in its goodwill impairment test (IAS 36). Reported per
    cash-generating unit, so they are a plausibility check for the WACC, not an input."""

    low: float
    high: float
    basis: Literal["after_tax", "pre_tax"]
    page: int
    source: str


class CompanyConfig(BaseModel):
    name: str
    report_file: str
    currency: str
    scale: Literal["units", "thousands", "millions", "billions"]
    fiscal_years: list[int]
    wacc: WaccInputs
    adjustments: Adjustments = Field(default_factory=Adjustments)
    impairment_test_rates: ImpairmentTestRates | None = None
    market_values: dict[int, MarketYear] = Field(default_factory=dict)
    reported_roic: ReportedRoic | None = None
    held_out: bool = False
    """True for the company that was added after all tuning, as a fair test."""


class MetricDefinition(BaseModel):
    statement: Literal["income_statement", "balance_sheet", "notes"]
    sign: Literal["positive", "signed", "expense_positive"]
    definition: str
    labels: list[str]


def _assumptions(path: Path | None) -> dict:
    return yaml.safe_load((path or CONFIG_DIR / "assumptions.yaml").read_text())


def load_companies(path: Path | None = None) -> dict[str, CompanyConfig]:
    data = _assumptions(path)
    return {key: CompanyConfig.model_validate(value) for key, value in data["companies"].items()}


def load_method(path: Path | None = None) -> Method:
    return Method.model_validate(_assumptions(path).get("method", {}))


def load_market(path: Path | None = None) -> MarketInputs:
    return MarketInputs.model_validate(_assumptions(path)["market"])


def load_metrics(path: Path | None = None) -> dict[str, MetricDefinition]:
    data = yaml.safe_load((path or CONFIG_DIR / "metrics.yaml").read_text())
    return {key: MetricDefinition.model_validate(value) for key, value in data["metrics"].items()}
