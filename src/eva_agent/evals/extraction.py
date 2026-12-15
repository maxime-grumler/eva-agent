"""Score an extraction run against the gold values.

Every (metric, year) gets one outcome:
  correct            matches gold within rounding
  wrong_year_column  equals the gold value of the other fiscal year
  sign_or_scale      off by a factor of 1,000 or by sign
  wrong_value        any other wrong number
  not_found          no value returned

Independently, the validation verdict is scored: did the checks flag the wrong values
(caught), and did they flag correct ones (false alarms)? Accuracy after validation counts a
flagged value as "not used", which is how the analysis treats it.
"""

from collections import Counter
from dataclasses import dataclass

from eva_agent.gold import load_gold


def matches(value: float, expected: float) -> bool:
    return abs(value - expected) <= max(0.051, abs(expected) * 0.0005)


def classify(value: float | None, expected: float, other_year: float | None) -> str:
    if value is None:
        return "not_found"
    if matches(value, expected):
        return "correct"
    if other_year is not None and matches(value, other_year):
        return "wrong_year_column"
    if any(matches(value, expected * f) for f in (-1, 1000, 0.001)):
        return "sign_or_scale"
    return "wrong_value"


@dataclass
class ExtractionScore:
    company: str
    rows: list[dict]

    @property
    def outcomes(self) -> Counter:
        return Counter(r["outcome"] for r in self.rows)

    @property
    def accuracy(self) -> float:
        return self.outcomes["correct"] / len(self.rows)

    @property
    def accepted_accuracy(self) -> float:
        """Share of values that are correct and passed validation."""
        return sum(r["outcome"] == "correct" and r["valid"] for r in self.rows) / len(self.rows)

    @property
    def errors_caught(self) -> tuple[int, int]:
        wrong = [r for r in self.rows if r["outcome"] not in ("correct", "not_found")]
        return sum(not r["valid"] for r in wrong), len(wrong)

    @property
    def false_alarms(self) -> tuple[int, int]:
        right = [r for r in self.rows if r["outcome"] == "correct"]
        return sum(not r["valid"] for r in right), len(right)


def score_extraction(company: str, extracted: list[dict]) -> ExtractionScore:
    """`extracted`: dicts with metric, year, value, valid, issues, page."""
    by_key = {(e["metric"], e["year"]): e for e in extracted}
    gold = {(g.metric, g.year): g for g in load_gold(company)}
    rows = []
    for (metric, year), g in sorted(gold.items()):
        e = by_key.get((metric, year), {})
        other = next((o.value for (m, y), o in gold.items() if m == metric and y != year), None)
        value = e.get("value")
        if g.value is None:
            # The report has no such line: "not found" is the right answer.
            outcome = "correct" if value is None else "wrong_value"
            valid = value is None or bool(e.get("valid"))
        else:
            outcome = classify(value, g.value, other)
            valid = bool(e.get("valid"))
        rows.append(
            {
                "metric": metric,
                "year": year,
                "gold": g.value,
                "value": value,
                "outcome": outcome,
                "valid": valid,
                "issues": e.get("issues", []),
                "page_ok": g.page is None or e.get("page") == g.page,
            }
        )
    return ExtractionScore(company, rows)
