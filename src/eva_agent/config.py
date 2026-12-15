"""Load and validate config/assumptions.yaml and config/metrics.yaml."""

from datetime import date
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


class TaxConfig(BaseModel):
    method: Literal["effective", "statutory"] = "effective"
    statutory_rate: SourcedValue = Field(default_factory=SourcedValue)


class WaccInputs(BaseModel):
    risk_free_rate: SourcedValue
    market_risk_premium: SourcedValue
    beta: SourcedValue
    cost_of_debt_pre_tax: SourcedValue
    debt_weight: SourcedValue

    def missing(self) -> list[str]:
        """Names of inputs that cannot be used yet."""
        return [
            name
            for name, item in self
            if item.value is None or not (item.source and item.source.strip())
        ]


class RdCapitalization(BaseModel):
    enabled: bool = False
    useful_life_years: int = Field(3, ge=1)


class Adjustments(BaseModel):
    rd_capitalization: RdCapitalization = Field(default_factory=RdCapitalization)
    operating_cash_share_of_revenue: float = Field(0.0, ge=0, lt=1)


class CompanyConfig(BaseModel):
    name: str
    report_file: str
    currency: str
    scale: Literal["units", "thousands", "millions", "billions"]
    fiscal_years: list[int]
    valuation_date: date
    tax: TaxConfig
    wacc: WaccInputs
    adjustments: Adjustments = Field(default_factory=Adjustments)


class MetricDefinition(BaseModel):
    statement: Literal["income_statement", "balance_sheet", "notes"]
    sign: Literal["positive", "signed", "expense_positive"]
    definition: str
    labels: list[str]


def load_companies(path: Path | None = None) -> dict[str, CompanyConfig]:
    data = yaml.safe_load((path or CONFIG_DIR / "assumptions.yaml").read_text())
    return {key: CompanyConfig.model_validate(value) for key, value in data["companies"].items()}


def load_metrics(path: Path | None = None) -> dict[str, MetricDefinition]:
    data = yaml.safe_load((path or CONFIG_DIR / "metrics.yaml").read_text())
    return {key: MetricDefinition.model_validate(value) for key, value in data["metrics"].items()}
