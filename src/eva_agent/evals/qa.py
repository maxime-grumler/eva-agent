"""The fixed question set and its grading. Expected answers come from gold values via the
same finance code, never from an LLM."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from eva_agent.analysis import analyze, base_case
from eva_agent.config import load_companies, load_market
from eva_agent.finance import Scenario, breakeven_ebit_margin, run_scenario
from eva_agent.gold import gold_absent, gold_metrics

PERCENT = {"roic", "wacc", "roic_reported", "momentum", "growth_share", "breakeven"}

QUESTIONS_FILE = Path(__file__).resolve().parents[3] / "evals" / "questions.yaml"


@dataclass(frozen=True)
class Question:
    id: str
    company: str
    kind: str
    question: str
    expect: dict
    must_mention: str | None = None
    """For comparison questions: the company the answer has to name."""
    added: str = "v1"
    """v1: the first question set. v2: harder questions added afterwards."""

    @property
    def unit(self) -> str:
        e = self.expect
        figure = e.get("calc") or e.get("compare") or ("breakeven" if "breakeven" in e else None)
        return "percent" if figure in PERCENT or figure == "roic_adjusted" else "EUR m"

    @property
    def companies(self) -> list[str]:
        """Reports the question needs: one company, or all of them for comparisons."""
        return list(load_companies()) if self.company == "all" else [self.company]


def load_questions(path: Path | None = None) -> list[Question]:
    return [Question(**q) for q in yaml.safe_load((path or QUESTIONS_FILE).read_text())]


def _analysis(company: str):
    return analyze(
        company,
        load_companies()[company],
        load_market(),
        gold_metrics(company),
        absent=gold_absent(company),
    )


def _calc(analysis, year: int, calc: str) -> float:
    y = analysis.year(year)
    return {
        "roic": lambda: y.eva.roic * 100,
        "roic_adjusted": lambda: y.eva.roic * 100,
        "roic_reported": lambda: y.reported.roic * 100,
        "wacc": lambda: y.wacc.wacc * 100,
        "eva": lambda: y.eva.eva,
        "eva_adjusted": lambda: y.eva.eva,
        "eva_reported": lambda: y.reported.eva,
        "nopat": lambda: y.nopat,
        "invested_capital": lambda: y.invested_capital_closing,
        "invested_capital_reported": lambda: y.reported_capital_closing,
        "momentum": lambda: analysis.momentum * 100,
        "growth_share": lambda: y.market.growth_share * 100,
    }[calc]()


def expected_value(q: Question) -> float:
    e = q.expect
    if "compare" in e:
        values = {k: _calc(_analysis(k), e["year"], e["compare"]) for k in q.companies}
        pick = max if e.get("pick", "max") == "max" else min
        return values[pick(values, key=values.get)]
    metrics = gold_metrics(q.company)
    if "metric" in e:
        return metrics[e["metric"]][e["year"]]
    if "change" in e:
        return metrics[e["change"]][2025] - metrics[e["change"]][2024]
    analysis = _analysis(q.company)
    y = analysis.year(e["year"])
    if "calc" in e:
        return _calc(analysis, e["year"], e["calc"])
    if "scenario" in e:
        return run_scenario(base_case(y), Scenario(**e["scenario"])).eva_change
    if "breakeven" in e:
        return breakeven_ebit_margin(base_case(y)) * 100
    if "bridge" in e:
        return next(b.eva_change for b in y.bridge if b.name.startswith(e["bridge"]))
    raise ValueError(f"unknown expectation in {q.id}")


def is_correct(q: Question, value: float | None, expected: float, answer: str = "") -> bool:
    """Percent answers within 0.1 pp; amounts within 1 % or EUR 1 m (rounding of inputs)."""
    if value is None:
        return False
    if q.must_mention and q.must_mention.lower() not in (answer or "").lower():
        return False
    if q.unit == "percent":
        return abs(value - expected) <= 0.1
    return abs(value - expected) <= max(1.0, abs(expected) * 0.01)
