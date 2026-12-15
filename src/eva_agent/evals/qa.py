"""The fixed question set and its grading. Expected answers come from gold values via the
same finance code, never from an LLM."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from eva_agent.analysis import analyze, base_case
from eva_agent.config import load_companies, load_market
from eva_agent.finance import Scenario, run_scenario
from eva_agent.gold import gold_metrics

QUESTIONS_FILE = Path(__file__).resolve().parents[3] / "evals" / "questions.yaml"


@dataclass(frozen=True)
class Question:
    id: str
    company: str
    kind: str
    question: str
    expect: dict

    @property
    def unit(self) -> str:
        return "percent" if self.expect.get("calc") in ("roic", "wacc") else "EUR m"


def load_questions(path: Path | None = None) -> list[Question]:
    return [Question(**q) for q in yaml.safe_load((path or QUESTIONS_FILE).read_text())]


def expected_value(q: Question) -> float:
    metrics = gold_metrics(q.company)
    e = q.expect
    if "metric" in e:
        return metrics[e["metric"]][e["year"]]
    if "change" in e:
        return metrics[e["change"]][2025] - metrics[e["change"]][2024]
    analysis = analyze(q.company, load_companies()[q.company], load_market(), metrics)
    y = analysis.year(e["year"])
    if "calc" in e:
        return {
            "roic": y.eva.roic * 100,
            "wacc": y.wacc.wacc * 100,
            "eva": y.eva.eva,
            "nopat": y.nopat,
            "invested_capital": y.invested_capital_closing,
        }[e["calc"]]
    if "scenario" in e:
        return run_scenario(base_case(y), Scenario(**e["scenario"])).eva_change
    raise ValueError(f"unknown expectation in {q.id}")


def is_correct(q: Question, value: float | None, expected: float) -> bool:
    """Percent answers within 0.1 pp; amounts within 1 % or EUR 1 m (rounding of inputs)."""
    if value is None:
        return False
    if q.unit == "percent":
        return abs(value - expected) <= 0.1
    return abs(value - expected) <= max(1.0, abs(expected) * 0.01)
