"""Every gold value checked directly against its PDF page (skipped when the PDFs are absent)."""

import re
from pathlib import Path

import pytest

from eva_agent.config import load_companies
from eva_agent.gold import load_gold, load_history

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def _norm(text: str) -> str:
    for a, b in (("–", "-"), ("−", "-"), ("\xa0", " "), (" ", " ")):
        text = text.replace(a, b)
    return " ".join(text.split())


def _printed(component: str) -> str:
    return f"{float(component):,.1f}" if "." in component else f"{int(component):,}"


COMPANIES = load_companies()
CURRENT = [(c.report_file, g) for key, c in COMPANIES.items() for g in load_gold(key)]
HISTORY = [(g.report_file, g) for g in load_history()]
CASES = CURRENT + HISTORY


def test_all_gold_values_verified():
    # 12 metrics x 2 years x 4 companies; history: opening balances 2023 and R&D history.
    assert len(CURRENT) == 96
    assert {g.status for _, g in CASES} == {"verified"}
    assert all(g.report_file for _, g in HISTORY)


def test_absent_values_say_why():
    absent = [g for _, g in CURRENT if g.value is None]
    assert {(g.company, g.metric) for g in absent} == {
        ("adidas", "one_off_result"),
        ("beiersdorf", "one_off_result"),
    }
    assert all(g.source_text and not g.components for g in absent)


PRINTED = [(pdf, g) for pdf, g in CASES if g.value is not None]


@pytest.mark.parametrize(
    ("pdf", "gold"),
    PRINTED,
    ids=[f"{g.company}-{g.metric}-{g.year}" for _, g in PRINTED],
)
def test_gold_value_is_printed_on_its_page(pdf, gold):
    pymupdf = pytest.importorskip("pymupdf")
    if not (RAW / pdf).exists():
        pytest.skip(f"{pdf} not in data/raw")
    doc = pymupdf.open(RAW / pdf)
    parts = gold.parts
    assert sum(float(n) for n, _ in parts) == pytest.approx(gold.value, abs=0.05)
    for number, page in parts:
        printed = _printed(number)
        assert printed in _norm(gold.source_text)
        text = _norm(doc[page - 1].get_text())
        assert re.search(r"(?<![\d,.])" + re.escape(printed) + r"(?!\d)", text), (printed, page)
