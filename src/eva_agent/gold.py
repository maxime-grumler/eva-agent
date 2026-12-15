"""Read the gold reference values in data/gold."""

import csv
from dataclasses import dataclass
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parents[2] / "data" / "gold"


@dataclass(frozen=True)
class GoldValue:
    company: str
    metric: str
    year: int
    value: float
    page: int
    components: str
    source_text: str
    status: str


def load_gold(company: str, directory: Path | None = None) -> list[GoldValue]:
    path = (directory or GOLD_DIR) / f"{company}.csv"
    with path.open(newline="") as fh:
        return [
            GoldValue(
                company=r["company"],
                metric=r["metric"],
                year=int(r["year"]),
                value=float(r["value"]),
                page=int(r["page"]),
                components=r["components"],
                source_text=r["source_text"],
                status=r["status"],
            )
            for r in csv.DictReader(fh)
        ]


def gold_metrics(company: str, directory: Path | None = None) -> dict[str, dict[int, float]]:
    table: dict[str, dict[int, float]] = {}
    for g in load_gold(company, directory):
        table.setdefault(g.metric, {})[g.year] = g.value
    return table
