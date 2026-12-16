"""Where validated metric values come from: an extraction run in Postgres, or the gold file.

Both give the same shape, so analysis, memo, agent and evaluation do not care which one they
use. The gold source lets you test the reasoning layer on known-correct inputs.
"""

from dataclasses import dataclass
from typing import Protocol

import psycopg

from eva_agent.analysis import Metrics
from eva_agent.gold import gold_absent, load_gold


@dataclass(frozen=True)
class Evidence:
    value: float
    page: int
    quote: str


class MetricSource(Protocol):
    label: str

    def evidence(self, company: str) -> dict[tuple[str, int], Evidence]: ...

    def absent(self, company: str) -> set[tuple[str, int]]:
        """(metric, year) pairs the report has no line for, as opposed to rejected values."""
        ...


def metrics_of(source: MetricSource, company: str) -> Metrics:
    table: Metrics = {}
    for (metric, year), e in source.evidence(company).items():
        table.setdefault(metric, {})[year] = e.value
    return table


class GoldSource:
    label = "hand-checked gold values (data/gold)"

    def evidence(self, company: str) -> dict[tuple[str, int], Evidence]:
        return {
            (g.metric, g.year): Evidence(g.value, g.page, g.source_text)
            for g in load_gold(company)
            if g.value is not None
        }

    def absent(self, company: str) -> set[tuple[str, int]]:
        return gold_absent(company)


class ExtractionSource:
    """Values of the newest extraction run that passed every validation check."""

    label = "LLM extraction, validated values only"

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def _latest_run(self, company: str) -> int | None:
        run = self.conn.execute(
            "SELECT id FROM runs WHERE company = %s AND kind = 'extraction' ORDER BY id DESC LIMIT 1",
            (company,),
        ).fetchone()
        return run[0] if run else None

    def evidence(self, company: str) -> dict[tuple[str, int], Evidence]:
        run_id = self._latest_run(company)
        if run_id is None:
            return {}
        rows = self.conn.execute(
            "SELECT metric, year, value, page, source_text FROM metrics WHERE run_id = %s AND valid",
            (run_id,),
        ).fetchall()
        return {(m, y): Evidence(v, p, q) for m, y, v, p, q in rows}

    def absent(self, company: str) -> set[tuple[str, int]]:
        """Values the model reported as not found. Rejected values are not in this set."""
        run_id = self._latest_run(company)
        if run_id is None:
            return set()
        rows = self.conn.execute(
            "SELECT metric, year FROM metrics WHERE run_id = %s"
            " AND issues = '[\"not_found\"]'::jsonb",
            (run_id,),
        ).fetchall()
        return {(m, y) for m, y in rows}
