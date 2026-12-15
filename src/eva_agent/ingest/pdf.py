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
# Change columns next to the values: "(34.1%)", "0.8pp", "+5%", "n.a."
_CHANGE = re.compile(r"^\(?[–\-−+]?\d+(?:\.\d+)?(?:%|pp)\)?$|^n\.a\.$")
# Note references without brackets, as in "Net sales 36" or "Revenue 7.1" or "09, 12,"
_NOTE_NUMBER = re.compile(r"^\d{1,2}(?:\.\d{1,2})?,?$")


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


_LINE_BREAK_HYPHEN = re.compile(r"(?<=[a-z])[-\u00ad]\n(?=[a-z])")


def clean_page_text(text: str) -> str:
    """Drop the repeated navigation header that ends with the "211/327" page marker and join
    words split by a hyphen at a line break ("develop-\nment" -> "development"), so keyword
    search and quote checks see whole words."""
    lines = text.splitlines()
    for i, line in enumerate(lines[:40]):
        if _PAGE_MARKER.match(line):
            lines = lines[i + 1 :]
            break
    text = "\n".join(line.rstrip() for line in lines).strip()
    return _LINE_BREAK_HYPHEN.sub("", text)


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
    for w in line:
        value = parse_number(w[4])
        is_day = value is not None and w[4].isdigit() and 1 <= value <= 31  # "31 Dec. 2025"
        if value is not None and not _YEAR.match(w[4]) and not is_day:
            return None
    years = {int(w[4]): (w[0] + w[2]) / 2 for w in line if _YEAR.match(w[4])}
    return years if len(years) >= 2 else None


def _segments(lines: list[list[tuple]]) -> list[tuple[float, float]]:
    """Split the page into side-by-side tables.

    Some reports print two statements next to each other (for example the income statement
    and the statement of comprehensive income). Then the header line repeats the years, and
    each repetition starts a new table to the right.
    """
    best: list[tuple] = []
    for line in lines:
        year_words = [w for w in line if _YEAR.match(w[4])]
        if _year_header(line) and len(year_words) > len(best):
            best = year_words
    bounds: list[tuple[float, float]] = []
    start, seen, last_right = 0.0, set(), 0.0
    for w in sorted(best, key=lambda w: w[0]):
        if w[4] in seen:
            bounds.append((start, last_right + 15))
            start, seen = last_right + 15, set()
        seen.add(w[4])
        last_right = w[2]
    bounds.append((start, float("inf")))
    return bounds


def _rows_from_lines(lines: list[list[tuple]], page_number: int) -> list[StatementRow]:
    rows: list[StatementRow] = []
    columns: dict[int, float] | None = None
    pending_label = ""

    for line in lines:
        header = _year_header(line)
        if header:
            columns = header
            pending_label = ""
            continue
        if columns is None:
            continue

        value_area = min(columns.values()) - 40
        label_words, note_words, numbers = [], [], []
        for w in line:
            token, x_center = w[4], (w[0] + w[2]) / 2
            if _CHANGE.match(token):
                continue  # change columns such as "(34.1%)" or "0.8pp" are not values
            value = parse_number(token)
            if value is not None and x_center >= value_area:
                numbers.append((value, x_center))
            elif _NOTE_REF.match(token) or (_NOTE_NUMBER.match(token) and label_words):
                note_words.append(token)
            else:
                label_words.append(token)

        label = " ".join(label_words)
        if not numbers:
            # Remember a wrapped label; reset on anything that does not look like one.
            pending_label = label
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


def extract_statement_rows(page: pymupdf.Page, page_number: int) -> list[StatementRow]:
    """Rebuild table rows (label, notes, value per year) from word positions.

    Only lines below a year header are used. Each number goes to the year column whose
    header is closest in x, so a row with an empty cell still lands in the right year.
    Side-by-side tables are split first and read one after the other.
    """
    lines = _lines(page)
    rows: list[StatementRow] = []
    for x0, x1 in _segments(lines):
        segment_lines = [[w for w in line if x0 <= w[0] < x1] for line in lines]
        rows.extend(_rows_from_lines([line for line in segment_lines if line], page_number))
    return rows


# --- statement page detection ---------------------------------------------------------

# Single-entity statements (HGB, "Commercial Code", "... AG in accordance with") are not the group.
_NOT_GROUP = r"(?!.*(hgb|commercial code|ag in accordance))"
STATEMENT_TITLES = {
    "income_statement": re.compile(
        _NOT_GROUP + r"(consolidated )?income statements?\b", re.IGNORECASE
    ),
    "balance_sheet": re.compile(
        _NOT_GROUP + r"(consolidated )?(statements? of financial position|balance sheets?)\b",
        re.IGNORECASE,
    ),
}
# Outline titles often start with a section number or an icon: "3.1.1 Income Statement".
_TITLE_PREFIX = re.compile(r"^[\W\d_]+")


def _title(text: str) -> str:
    return _TITLE_PREFIX.sub("", text.strip())


_OTHER_STATEMENT = re.compile(
    r"income statement|comprehensive income|cash flows?|changes in (group )?equity", re.IGNORECASE
)


def _table_size(page: pymupdf.Page, number: int) -> int:
    """Number of rows with values for at least two years: a measure of "this is the table"."""
    return sum(len(r.values) >= 2 for r in extract_statement_rows(page, number))


def find_statement_pages(doc: pymupdf.Document) -> dict[str, list[int]]:
    """Locate the primary statements.

    Candidates come from the outline (titles that start with the statement name), with page
    headings as fallback. A title can appear twice, for example once in a management report
    summary, so the candidate with the largest table wins. A balance sheet that continues
    on the next page (assets, then equity and liabilities) takes that page too.
    """
    candidates: dict[str, list[int]] = {key: [] for key in STATEMENT_TITLES}
    for _, title, page in doc.get_toc():
        for key, pattern in STATEMENT_TITLES.items():
            if pattern.match(_title(title)) and page not in candidates[key]:
                candidates[key].append(page)
    for key, pattern in STATEMENT_TITLES.items():
        if candidates[key]:
            continue
        for i in range(doc.page_count):
            if pattern.match(_title(clean_page_text(doc[i].get_text())[:300])):
                candidates[key].append(i + 1)

    found: dict[str, list[int]] = {}
    for key, pages in candidates.items():
        if not pages:
            found[key] = []
            continue
        best = max(pages, key=lambda p: _table_size(doc[p - 1], p))
        found[key] = [best]
        nxt = best + 1
        if key == "balance_sheet" and nxt <= doc.page_count:
            head = clean_page_text(doc[nxt - 1].get_text())[:300]
            if not _OTHER_STATEMENT.search(head) and _table_size(doc[nxt - 1], nxt) >= 5:
                found[key].append(nxt)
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
