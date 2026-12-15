"""Every gold value checked directly against its PDF page (skipped when the PDFs are absent)."""

import re
from pathlib import Path

import pytest

from eva_agent.config import load_companies
from eva_agent.gold import load_gold

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def _norm(text: str) -> str:
    for a, b in (("–", "-"), ("−", "-"), ("\xa0", " "), (" ", " ")):
        text = text.replace(a, b)
    return " ".join(text.split())


def _printed(component: str) -> str:
    return f"{float(component):,.1f}" if "." in component else f"{int(component):,}"


CASES = [(key, c.report_file, g) for key, c in load_companies().items() for g in load_gold(key)]


def test_sixty_values_all_verified():
    assert len(CASES) == 60
    assert {g.status for _, _, g in CASES} == {"verified"}


@pytest.mark.parametrize(
    ("company", "pdf", "gold"), CASES, ids=[f"{k}-{g.metric}-{g.year}" for k, _, g in CASES]
)
def test_gold_value_is_printed_on_its_page(company, pdf, gold):
    pymupdf = pytest.importorskip("pymupdf")
    if not (RAW / pdf).exists():
        pytest.skip(f"{pdf} not in data/raw")
    page = _norm(pymupdf.open(RAW / pdf)[gold.page - 1].get_text())
    parts = gold.components.split("+")
    assert sum(map(float, parts)) == pytest.approx(gold.value, abs=0.05)
    for part in parts:
        printed = _printed(part)
        assert printed in _norm(gold.source_text)
        assert re.search(r"(?<![\d,.])" + re.escape(printed) + r"(?!\d)", page)
