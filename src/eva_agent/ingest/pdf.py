"""Parse an annual report PDF into pages and statement rows, keeping page numbers.

Two outputs:
- Pages with clean text and the report section they belong to (for search and RAG).
- Statement rows rebuilt from word positions: label, note references and one value per
  year column (for extraction and validation).

Why rows are rebuilt from word positions: generic table detection merges adjacent number
columns and drops the year header on typical annual report layouts. Here each number is
assigned to the nearest year column by its x position, which works for any column count.
"""

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pymupdf

# Numbers as printed in reports: 1,234 / –1,234 / (1,234) / 6.14 / 12.5%
_NUMBER = re.compile(r"^\(?[–\-−]?\d{1,3}(?:,\d{3})*(?:\.\d+)?\)?%?$")
_YEAR = re.compile(r"^(19|20)\d{2}$")
_NOTE_REF = re.compile(r"^\(?[A-Z]\.\d+\)?,?$")
_PAGE_MARKER = re.compile(r"^\s*\d+\s*/\s*\d+\s*$")


def parse_number(token: str) -> float | None:
    """Turn a printed number into a float. Returns None if the token is not a number.

    Handles thousands separators, en dash and minus sign as negative, and accounting
    parentheses: "(1,234)" is -1234.
    """
    t = token.strip().replace(" ", "").replace("\xa0", "")
    if not _NUMBER.match(t):
        return None
    negative = t.startswith("(") or any(m in t for m in "–-−")
    digits = re.sub(r"[^\d.]", "", t)
    if not digits or digits == ".":
        return None
    value = float(digits)
    return -value if negative else value


@dataclass
class StatementRow:
    page: int
    label: str
    notes: str
    values: dict[int, float]
    """Value per fiscal year column."""
    source_text: str
    """The printed line as it appears in the report."""


@dataclass
class Page:
    number: int
    """1-based page number. In this report it equals the printed page number."""
    section: str
    text: str
    rows: list[StatementRow] = field(default_factory=list)


@dataclass
class Report:
    path: str
    page_count: int
    pages: list[Page]
    statement_pages: dict[str, list[int]]

    def page(self, number: int) -> Page:
        return self.pages[number - 1]

    def to_dict(self) -> dict:
        return asdict(self)


# --- text cleanup ---------------------------------------------------------------------


def clean_page_text(text: str) -> str:
    """Drop the repeated navigation header that ends with the "211/327" page marker."""
    lines = text.splitlines()
    for i, line in enumerate(lines[:40]):
        if _PAGE_MARKER.match(line):
            lines = lines[i + 1 :]
            break
    return "\n".join(line.rstrip() for line in lines).strip()


def section_for_pages(toc: list[list], page_count: int) -> list[str]:
    """For every page, the deepest outline heading that starts on or before it."""
    sections = [""] * page_count
    path: list[str] = []
    entries = sorted(
        ((p, lvl, title.strip()) for lvl, title, p in toc if p > 0), key=lambda e: e[0]
    )
    idx = 0
    for page in range(1, page_count + 1):
        while idx < len(entries) and entries[idx][0] <= page:
            _, lvl, title = entries[idx]
            path = path[: lvl - 1] + [title]
            idx += 1
        sections[page - 1] = " > ".join(path)
    return sections


# --- statement rows -------------------------------------------------------------------


def _lines(page: pymupdf.Page, y_tolerance: float = 3.0) -> list[list[tuple]]:
    """Group words into visual lines by their vertical position, sorted left to right."""
    words = sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines: list[list[tuple]] = []
    current_y = None
    for w in words:
        y = (w[1] + w[3]) / 2
        if current_y is None or abs(y - current_y) > y_tolerance:
            lines.append([])
            current_y = y
        lines[-1].append(w)
    return [sorted(line, key=lambda w: w[0]) for line in lines]


def _year_header(line: list[tuple]) -> dict[int, float] | None:
    """If the line is a column header like "Notes 2025 2024 2023", return year -> x center."""
    years = {int(w[4]): (w[0] + w[2]) / 2 for w in line if _YEAR.match(w[4])}
    return years if len(years) >= 2 else None


def extract_statement_rows(page: pymupdf.Page, page_number: int) -> list[StatementRow]:
    """Rebuild table rows (label, notes, value per year) from word positions.

    Only lines below a year header are used. Each number goes to the year column whose
    header is closest in x. Lines without numbers are kept as label prefixes when the next
    line continues the label in lower case (wrapped labels).
    """
    rows: list[StatementRow] = []
    columns: dict[int, float] | None = None
    pending_label = ""

    for line in _lines(page):
        header = _year_header(line)
        if header and all(_YEAR.match(w[4]) or not parse_number(w[4]) for w in line):
            columns = header
            pending_label = ""
            continue
        if columns is None:
            continue

        label_words, note_words, numbers = [], [], []
        for w in line:
            token = w[4]
            value = parse_number(token)
            if value is not None and w[0] > min(columns.values()) - 60:
                numbers.append((value, (w[0] + w[2]) / 2))
            elif _NOTE_REF.match(token):
                note_words.append(token)
            else:
                label_words.append(token)

        label = " ".join(label_words)
        if not numbers:
            # Remember a wrapped label; reset on anything that does not look like one.
            pending_label = label if label else ""
            continue
        if pending_label and label[:1].islower():
            label = f"{pending_label} {label}"
        pending_label = ""

        values: dict[int, float] = {}
        for value, x in numbers:
            year = min(columns, key=lambda y: abs(columns[y] - x))
            values.setdefault(year, value)
        rows.append(
            StatementRow(
                page=page_number,
                label=label,
                notes=" ".join(note_words),
                values=values,
                source_text=" ".join(w[4] for w in line),
            )
        )
    return rows


# --- statement page detection ---------------------------------------------------------

STATEMENT_TITLES = {
    "income_statement": re.compile(r"consolidated income statements?\b", re.IGNORECASE),
    "balance_sheet": re.compile(r"consolidated statements? of financial position", re.IGNORECASE),
}


def find_statement_pages(doc: pymupdf.Document) -> dict[str, list[int]]:
    """Locate the primary statements, from the outline first and page titles as fallback."""
    found: dict[str, list[int]] = {key: [] for key in STATEMENT_TITLES}
    for _, title, page in doc.get_toc():
        for key, pattern in STATEMENT_TITLES.items():
            if pattern.match(title.strip()) and page not in found[key]:
                found[key].append(page)
    for key, pattern in STATEMENT_TITLES.items():
        if found[key]:
            continue
        for i in range(doc.page_count):
            head = clean_page_text(doc[i].get_text())[:300]
            if pattern.match(head):
                found[key].append(i + 1)
    return found


# --- entry point ----------------------------------------------------------------------


def parse_report(path: str | Path) -> Report:
    path = Path(path)
    doc = pymupdf.open(path)
    sections = section_for_pages(doc.get_toc(), doc.page_count)
    statement_pages = find_statement_pages(doc)
    statement_set = {p for pages in statement_pages.values() for p in pages}

    pages = []
    for i in range(doc.page_count):
        number = i + 1
        page = Page(number=number, section=sections[i], text=clean_page_text(doc[i].get_text()))
        if number in statement_set:
            page.rows = extract_statement_rows(doc[i], number)
        pages.append(page)
    return Report(
        path=str(path),
        page_count=doc.page_count,
        pages=pages,
        statement_pages=statement_pages,
    )
