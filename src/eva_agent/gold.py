"""Read the hand-checked reference values in data/gold.

Two kinds of files:

- `<company>.csv`: the metrics of the current report (fiscal years 2025 and 2024). They are the
  answer key for the extraction evaluation.
- `history.csv`: older values from earlier reports (opening balances for 2023, R&D history).
  The analysis needs them, but they are not part of the extraction test.

`components` lists the printed numbers that add up to the value. A component may name its own
page as `number@page` when the parts are printed on different pages. An empty `value` means
"the report has no such line"; the extraction is expected to say "not found" there.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parents[2] / "data" / "gold"


@dataclass(frozen=True)
class GoldValue:
    company: str
    metric: str
    year: int
    value: float | None
    page: int | None
    components: str
    source_text: str
    status: str
    report_file: str | None = None
    """Only in history.csv: the report the value was read from."""

    @property
    def parts(self) -> list[tuple[str, int | None]]:
        """(printed number, page) for each component."""
        out = []
        for part in filter(None, self.components.split("+")):
            number, _, page = part.partition("@")
            out.append((number, int(page) if page else self.page))
        return out


def _row(r: dict) -> GoldValue:
    return GoldValue(
        company=r["company"],
        metric=r["metric"],
        year=int(r["year"]),
        value=float(r["value"]) if r["value"].strip() else None,
        page=int(r["page"]) if r["page"].strip() else None,
        components=r["components"],
        source_text=r["source_text"],
        status=r["status"],
        report_file=r.get("report_file") or None,
    )


def _read(path: Path) -> list[GoldValue]:
    with path.open(newline="") as fh:
        return [_row(r) for r in csv.DictReader(fh)]


def load_gold(company: str, directory: Path | None = None) -> list[GoldValue]:
    return _read((directory or GOLD_DIR) / f"{company}.csv")


def load_history(company: str | None = None, directory: Path | None = None) -> list[GoldValue]:
    path = (directory or GOLD_DIR) / "history.csv"
    if not path.exists():
        return []
    return [g for g in _read(path) if company is None or g.company == company]


def _table(values: list[GoldValue]) -> dict[str, dict[int, float]]:
    table: dict[str, dict[int, float]] = {}
    for g in values:
        if g.value is not None:
            table.setdefault(g.metric, {})[g.year] = g.value
    return table


def gold_metrics(company: str, directory: Path | None = None) -> dict[str, dict[int, float]]:
    return _table(load_gold(company, directory))


def gold_absent(company: str, directory: Path | None = None) -> set[tuple[str, int]]:
    """(metric, year) pairs for which the report has no such line."""
    return {(g.metric, g.year) for g in load_gold(company, directory) if g.value is None}


def history_metrics(company: str, directory: Path | None = None) -> dict[str, dict[int, float]]:
    return _table(load_history(company, directory))
