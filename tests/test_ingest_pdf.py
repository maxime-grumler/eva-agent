"""Parser tests. The synthetic PDF tests run everywhere (also in CI). The SAP tests run only
when the report is present in data/raw, because the PDF is not part of the repository."""

from pathlib import Path

import pymupdf
import pytest

from eva_agent.ingest.pdf import (
    clean_page_text,
    extract_statement_rows,
    parse_number,
    parse_report,
    section_for_pages,
)

# --- number parsing -------------------------------------------------------------------


@pytest.mark.parametrize(
    "token,expected",
    [
        ("36,800", 36800),
        ("–5,480", -5480),  # en dash, as printed in reports
        ("−5,480", -5480),  # unicode minus sign
        ("-5,480", -5480),
        ("(1,234)", -1234),  # accounting parentheses
        ("6.14", 6.14),
        ("0", 0),
        ("12.5%", 12.5),
    ],
)
def test_parse_number(token, expected):
    assert parse_number(token) == pytest.approx(expected)


@pytest.mark.parametrize("token", ["Revenue", "(D.9)", "–", "", "1,23", "2025a"])
def test_parse_number_rejects_non_numbers(token):
    assert parse_number(token) is None


# --- text cleanup and sections --------------------------------------------------------


def test_clean_page_text_drops_navigation_header():
    raw = (
        "Integrated Report 2025\nTo Our\nStakeholders\n 211/327 \nConsolidated Income Statements\n"
    )
    assert clean_page_text(raw) == "Consolidated Income Statements"


def test_section_for_pages_uses_deepest_heading():
    toc = [[1, "Report", 1], [2, "Notes", 3], [3, "Goodwill", 4], [2, "Five-Year Summary", 6]]
    sections = section_for_pages(toc, 6)
    assert sections[0] == "Report"
    assert sections[3] == "Report > Notes > Goodwill"
    assert sections[4] == "Report > Notes > Goodwill"
    assert sections[5] == "Report > Five-Year Summary"


# --- statement rows from a synthetic PDF ----------------------------------------------


def _page_with_table(lines: list[tuple[float, str]]) -> pymupdf.Page:
    """Build a one-page PDF. Each line is (y, text) where text columns are separated by '|'
    and placed at fixed x positions: label, notes, 2025, 2024."""
    doc = pymupdf.open()
    page = doc.new_page()
    # A Unicode font, because the built-in base fonts cannot render the en dash "–".
    page.insert_font(fontname="uni", fontbuffer=pymupdf.Font("cjk").buffer)
    xs = [50, 250, 380, 460]
    for y, text in lines:
        for x, cell in zip(xs, text.split("|"), strict=False):
            if cell:
                page.insert_text((x, y), cell, fontsize=9, fontname="uni")
    return page


def test_rows_are_assigned_to_year_columns():
    page = _page_with_table(
        [
            (100, "€ millions|Notes|2025|2024"),
            (120, "Total revenue|(A.1)|36,800|34,176"),
            (135, "Restructuring|(B.6)|–3|–3,144"),
        ]
    )
    rows = extract_statement_rows(page, page_number=7)
    assert [r.label for r in rows] == ["Total revenue", "Restructuring"]
    assert rows[0].values == {2025: 36800, 2024: 34176}
    assert rows[0].notes == "(A.1)"
    assert rows[1].values == {2025: -3, 2024: -3144}
    assert rows[0].page == 7


def test_missing_value_goes_to_the_right_column():
    # Only a 2024 value: it must not be read as 2025.
    page = _page_with_table([(100, "|Notes|2025|2024"), (120, "Discontinued|||512")])
    rows = extract_statement_rows(page, page_number=1)
    assert rows[0].values == {2024: 512}


def test_lines_above_the_year_header_are_ignored():
    page = _page_with_table(
        [(80, "Page title|||"), (100, "|Notes|2025|2024"), (120, "Cash||8,220|9,609")]
    )
    rows = extract_statement_rows(page, page_number=1)
    assert [r.label for r in rows] == ["Cash"]


def test_source_text_keeps_the_printed_line():
    page = _page_with_table([(100, "|Notes|2025|2024"), (120, "Restructuring|(B.6)|–3|–3,144")])
    row = extract_statement_rows(page, page_number=1)[0]
    assert "–3,144" in row.source_text


def _page_with_cells(cells: list[tuple[float, float, str]]) -> pymupdf.Page:
    """One-page PDF with text at explicit (x, y) positions."""
    doc = pymupdf.open()
    page = doc.new_page(width=842)
    page.insert_font(fontname="uni", fontbuffer=pymupdf.Font("cjk").buffer)
    for x, y, text in cells:
        page.insert_text((x, y), text, fontsize=9, fontname="uni")
    return page


def test_change_column_and_bare_note_numbers_are_not_values():
    # adidas layout: "Net sales  36  24,811  23,683  4.8%"
    page = _page_with_cells(
        [(380, 100, "2025"), (460, 100, "2024"), (540, 100, "Change")]
        + [(50, 120, "Net sales"), (250, 120, "36"), (375, 120, "24,811")]
        + [(455, 120, "23,683"), (540, 120, "(4.8%)")]
    )
    row = extract_statement_rows(page, page_number=1)[0]
    assert row.label == "Net sales"
    assert row.notes == "36"
    assert row.values == {2025: 24811, 2024: 23683}


def test_side_by_side_tables_and_date_headers():
    # Heidelberg layout: assets left, equity and liabilities right, "31 Dec. 2024" headers,
    # and the older year first.
    header = [
        (200, "31 Dec. 2024"),
        (280, "31 Dec. 2025"),
        (620, "31 Dec. 2024"),
        (700, "31 Dec. 2025"),
    ]
    page = _page_with_cells(
        [(x, 100, t) for x, t in header]
        + [(40, 120, "Goodwill"), (205, 120, "8,975.7"), (285, 120, "8,826.7")]
        + [(430, 120, "Total equity"), (625, 120, "19,974.8"), (705, 120, "19,300.9")]
    )
    rows = extract_statement_rows(page, page_number=1)
    assert [r.label for r in rows] == ["Goodwill", "Total equity"]
    assert rows[0].values == {2024: 8975.7, 2025: 8826.7}
    assert rows[1].values == {2024: 19974.8, 2025: 19300.9}


# --- the real SAP report --------------------------------------------------------------

SAP_PDF = Path(__file__).resolve().parents[1] / "data/raw/SAP-Integrated-Report-2025.pdf"
needs_sap = pytest.mark.skipif(not SAP_PDF.exists(), reason="SAP report not in data/raw")


@pytest.fixture(scope="module")
def sap():
    return parse_report(SAP_PDF)


def _row(report, page: int, label: str):
    return next(r for r in report.page(page).rows if r.label == label)


@needs_sap
def test_sap_statement_pages(sap):
    assert sap.statement_pages == {"income_statement": [211], "balance_sheet": [213]}


@needs_sap
def test_sap_income_statement_values(sap):
    # Values as printed on page 211 of the SAP Integrated Report 2025.
    assert _row(sap, 211, "Total revenue").values == {2025: 36800, 2024: 34176, 2023: 31207}
    assert _row(sap, 211, "Operating profit").values[2025] == 9617
    assert _row(sap, 211, "Income tax expense").values[2025] == -2944


@needs_sap
def test_sap_balance_sheet_balances(sap):
    assets = _row(sap, 213, "Total assets").values
    equity_and_liabilities = _row(sap, 213, "Total equity and liabilities").values
    assert assets == equity_and_liabilities == {2025: 70362, 2024: 74237}


@needs_sap
def test_sap_page_sections(sap):
    assert "Goodwill Impairment Test" in sap.page(258).section


RAW = Path(__file__).resolve().parents[1] / "data/raw"


@pytest.mark.parametrize(
    "file,expected",
    [
        ("adidas-Annual-Report-2025.pdf", {"income_statement": [311], "balance_sheet": [309, 310]}),
        ("Heidelberg-Materials-ASR-2025.pdf", {"income_statement": [214], "balance_sheet": [216]}),
        # Outline titles "3.1.1 Income Statement" without "consolidated", and the single-entity
        # statements of the parent company ("... in accordance with HGB") must be skipped.
        ("Beiersdorf-Annual-Report-2025.pdf", {"income_statement": [233], "balance_sheet": [235]}),
        # Outline titles that start with an icon character.
        ("SAP-Integrated-Report-2022.pdf", {"income_statement": [158], "balance_sheet": [160]}),
    ],
)
def test_statement_pages_other_layouts(file, expected):
    if not (RAW / file).exists():
        pytest.skip(f"{file} not in data/raw")
    from eva_agent.ingest.pdf import find_statement_pages

    assert find_statement_pages(pymupdf.open(RAW / file)) == expected


def test_clean_page_text_joins_hyphenated_line_breaks():
    from eva_agent.ingest.pdf import clean_page_text

    text = "Spending on research and develop-\nment of €119.8 million\nnon-\nCurrent stays"
    assert (
        clean_page_text(text)
        == "Spending on research and development of €119.8 million\nnon-\nCurrent stays"
    )
