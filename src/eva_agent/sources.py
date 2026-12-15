"""Where validated metric values come from: an extraction run in Postgres, or the gold file.

Both give the same shape, so analysis, memo, agent and evaluation do not care which one they
use. The gold source lets you test the reasoning layer on known-correct inputs.
"""

from dataclasses import dataclass
from typing import Protocol

import psycopg

from eva_agent.analysis import Metrics
from eva_agent.gold import load_gold


@dataclass(frozen=True)
class Evidence:
    value: float
    page: int
    quote: str


class MetricSource(Protocol):
    label: str

    def evidence(self, company: str) -> dict[tuple[str, int], Evidence]: ...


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


class ExtractionSource:
    """Values of the newest extraction run that passed every validation check."""

    label = "LLM extraction, validated values only"

    def __init__(self, conn: psycopg.Connection):
        self.conn = conn

    def evidence(self, company: str) -> dict[tuple[str, int], Evidence]:
        run = self.conn.execute(
            "SELECT id FROM runs WHERE company = %s AND kind = 'extraction' ORDER BY id DESC LIMIT 1",
            (company,),
        ).fetchone()
        if run is None:
            return {}
        rows = self.conn.execute(
            "SELECT metric, year, value, page, source_text FROM metrics WHERE run_id = %s AND valid",
            (run[0],),
        ).fetchall()
        return {(m, y): Evidence(v, p, q) for m, y, v, p, q in rows}
