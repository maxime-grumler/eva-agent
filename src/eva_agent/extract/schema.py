"""What the LLM must return, and the validated result after Python has checked it.

The LLM returns numbers *as printed* (strings) with the exact quote and page. Python parses
them, applies the sign convention and adds components. So the LLM never does arithmetic and
every number can be traced back to a quote.
"""

from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict

METRIC_NAMES = [
    "revenue",
    "ebit",
    "profit_before_tax",
    "income_tax_expense",
    "rd_expense",
    "total_assets",
    "total_equity",
    "financial_debt",
    "lease_liabilities",
    "cash",
    "non_operating_investments",
    "one_off_result",
]


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str
    value_as_printed: str
    page: int
    source_text: str


class ExtractedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: str
    year: int
    found: bool
    unit: str
    components: list[Component]
    comment: str


class ExtractionOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    values: list[ExtractedItem]


def _obj(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


# JSON schema for output_config.format, written out by hand so it is explicit and stable.
OUTPUT_SCHEMA = _obj(
    {
        "values": {
            "type": "array",
            "items": _obj(
                {
                    "metric": {"type": "string", "enum": METRIC_NAMES},
                    "year": {"type": "integer"},
                    "found": {"type": "boolean"},
                    "unit": {"type": "string"},
                    "components": {
                        "type": "array",
                        "items": _obj(
                            {
                                "label": {"type": "string"},
                                "value_as_printed": {"type": "string"},
                                "page": {"type": "integer"},
                                "source_text": {"type": "string"},
                            }
                        ),
                    },
                    "comment": {"type": "string"},
                }
            ),
        }
    }
)


@dataclass
class MetricValue:
    """A metric after parsing and validation."""

    metric: str
    year: int
    value: float | None
    unit: str
    page: int | None
    source_text: str
    components: list[Component]
    issues: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return self.value is not None and not self.issues
