"""Fault injection: how many typical extraction errors does the validation catch?

The extraction evaluation can only count errors the model happened to make. Here the errors
are made on purpose. Start from a perfect answer (the gold values, quoted as printed), break
one value in one typical way, run the unchanged validation, and record whether that value is
rejected. No LLM is involved, so the result is exact and repeatable.

Fault types:

other_year     the number from the other year's column, with the same quote line
thousands      the number written in thousands (x 1000)
wrong_unit     the right number, labeled as EUR thousands
wrong_page     the right number and quote, cited with the next page
invented_quote a number 10 % off, with a quote changed to match (a hallucinated quote)
wrong_line     the number of the neighbouring line on the same statement page, quoted correctly
missing_part   one part of a multi-part value left out (for example the current portion)
"""

import copy
from collections import Counter
from dataclasses import dataclass, field

import psycopg

from eva_agent.extract.extractor import validate_output
from eva_agent.gold import GoldValue, load_gold
from eva_agent.ingest.store import latest_report_id

FAULTS = [
    "other_year",
    "thousands",
    "wrong_unit",
    "wrong_page",
    "invented_quote",
    "wrong_line",
    "missing_part",
]


def printed(number: str | float) -> str:
    """A gold component as the report prints it: 8,080 or 124.6 or -263.9."""
    text = str(number)
    return f"{float(text):,.1f}" if "." in text else f"{int(float(text)):,}"


def quote_for(source_text: str, number: str) -> str:
    """The part of a multi-line gold quote that contains this number."""
    parts = source_text.split(" / ")
    bare = number.lstrip("-")
    return next((p for p in parts if bare in p), source_text)


def item_for(g: GoldValue) -> dict:
    """What a model that copies the hand-checked value would return."""
    return {
        "metric": g.metric,
        "year": g.year,
        "found": g.value is not None,
        "unit": "€ millions",
        "components": [
            {
                "label": g.metric,
                "value_as_printed": printed(number),
                "page": page,
                "source_text": quote_for(g.source_text, printed(number)),
            }
            for number, page in g.parts
        ],
        "comment": "",
    }


def perfect_output(company: str) -> dict:
    return {"values": [item_for(g) for g in load_gold(company)]}


def _neighbour_line(conn: psycopg.Connection, company: str, g: GoldValue) -> dict | None:
    """The next statement row on the gold page with a different number, as a component."""
    report = latest_report_id(conn, company)
    rows = conn.execute(
        "SELECT value, source_text FROM statement_rows WHERE report_id = %s AND page = %s "
        "AND year = %s ORDER BY id",
        (report, g.page, g.year),
    ).fetchall()
    target = abs(g.value)
    idx = next((i for i, (v, _) in enumerate(rows) if abs(abs(v) - target) < 0.05), None)
    if idx is None:
        return None
    for value, text in rows[idx + 1 :] + rows[:idx]:
        if abs(abs(value) - target) < 0.05 or value == 0:
            continue
        number = printed(f"{abs(value):.1f}" if value != int(value) else str(int(abs(value))))
        if number in text.replace("–", "-"):
            return {
                "label": g.metric,
                "value_as_printed": number,
                "page": g.page,
                "source_text": text,
            }
    return None


def mutate(
    fault: str, item: dict, g: GoldValue, gold: dict, conn: psycopg.Connection, company: str
) -> dict | None:
    """The item with one fault, or None if the fault does not apply to this value."""
    if g.value is None:
        return None
    out = copy.deepcopy(item)
    comps = out["components"]
    if fault == "other_year":
        other = gold.get((g.metric, g.year - 1)) or gold.get((g.metric, g.year + 1))
        if other is None or other.value is None or other.value == g.value:
            return None
        out["components"] = item_for(other)["components"]
    elif fault == "thousands":
        for c in comps:
            num = float(c["value_as_printed"].replace(",", ""))
            c["value_as_printed"] = printed(str(int(num * 1000)))
    elif fault == "wrong_unit":
        out["unit"] = "€ thousands"
    elif fault == "wrong_page":
        for c in comps:
            c["page"] += 1
    elif fault == "invented_quote":
        for c in comps:
            old = c["value_as_printed"]
            num = float(old.replace(",", ""))
            new = printed(f"{num * 1.1:.1f}") if "." in old else printed(str(round(num * 1.1)))
            if new == old:
                new = printed(str(int(num) + 1))
            c["value_as_printed"] = new
            c["source_text"] = c["source_text"].replace(old.lstrip("-"), new.lstrip("-"))
    elif fault == "wrong_line":
        line = _neighbour_line(conn, company, g) if len(comps) == 1 else None
        if line is None:
            return None
        out["components"] = [line]
    elif fault == "missing_part":
        if len(comps) < 2:
            return None
        out["components"] = comps[:-1]
    return out


@dataclass
class FaultResult:
    rows: list[dict] = field(default_factory=list)

    def summary(self) -> dict[str, tuple[int, int]]:
        """fault -> (caught, applicable)."""
        tried = Counter(r["fault"] for r in self.rows)
        caught = Counter(r["fault"] for r in self.rows if r["caught"])
        return {f: (caught[f], tried[f]) for f in FAULTS if tried[f]}

    @property
    def total(self) -> tuple[int, int]:
        return sum(r["caught"] for r in self.rows), len(self.rows)


def run_faults(conn: psycopg.Connection, company: str, years: list[int]) -> FaultResult:
    golds = load_gold(company)
    gold = {(g.metric, g.year): g for g in golds}
    base = perfect_output(company)
    result = FaultResult()
    for i, g in enumerate(golds):
        for fault in FAULTS:
            broken = mutate(fault, base["values"][i], g, gold, conn, company)
            if broken is None:
                continue
            raw = copy.deepcopy(base)
            raw["values"][i] = broken
            value = next(
                v
                for v in validate_output(conn, company, years, raw)
                if (v.metric, v.year) == (g.metric, g.year)
            )
            result.rows.append(
                {
                    "company": company,
                    "metric": g.metric,
                    "year": g.year,
                    "fault": fault,
                    "caught": not value.valid,
                    "issues": value.issues,
                }
            )
    return result
