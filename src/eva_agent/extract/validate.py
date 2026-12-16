"""Deterministic checks on extracted values. Nothing here calls an LLM.

Per value:
- quote_not_on_page   the quoted source text cannot be found on the cited page, or its label
                      does not belong to the table row its numbers come from
- value_not_in_quote  the printed number does not appear in its own quote
- unparseable_value   the printed number is not a number
- wrong_scale         the unit is not millions
- not_in_statement    cited a statement page, but no statement row has this value for this year
                      (catches the classic "took the prior-year column" error)
- wrong_statement     an income statement metric quoted from the balance sheet or vice versa
                      (adidas labels both tax expense and tax liabilities "Income taxes")
- not_found           the model reported that it could not find the value

Per company and year (plausibility):
- equity_above_assets, ebit_above_revenue, tax_above_profit, cash_above_assets,
  debt_above_assets
"""

import re
from collections.abc import Iterable

from eva_agent.config import MetricDefinition
from eva_agent.extract.schema import ExtractedItem, MetricValue
from eva_agent.ingest.pdf import parse_number

_DASHES = str.maketrans({"–": "-", "−": "-", "—": "-", "­": "", " ": " ", "\xa0": " "})


def normalize(text: str) -> str:
    text = text.translate(_DASHES)
    text = re.sub(r"-\s+(?=[a-z])", "", text)  # words split by a hyphen at a line break
    return re.sub(r"\s+", " ", text).strip().lower()


def quote_on_page(quote: str, page_text: str) -> bool:
    """Exact match after normalization, or near-exact: all numbers of the quote and at least
    85 % of its words appear on the page. Tables are often extracted in a different order
    than they are printed, so a strict substring test would reject correct quotes."""
    q, p = normalize(quote), normalize(page_text)
    if not q:
        return False
    if q in p:
        return True
    tokens = q.replace("/", " ").split()
    page_tokens = set(p.replace("/", " ").split())
    numbers = [t for t in tokens if re.search(r"\d", t)]
    if any(n.strip(".,;:()") not in {t.strip(".,;:()") for t in page_tokens} for n in numbers):
        return False
    hits = sum(t in page_tokens for t in tokens)
    return hits / len(tokens) >= 0.85


def quote_matches_row(quote: str, rows: Iterable[str]) -> bool:
    """One parsed table row holds all numbers of the quote and shares its label.

    Stops a quote that puts an invented label in front of real numbers, such as "Revenue 2,056"
    when the page prints "Operating profit 2,056". At least half of the row's own label words
    must be in the quote; a wrapped label may add words that are not in the row."""

    def split(text: str) -> tuple[set[str], set[str]]:
        tokens = {t.strip(".,;:()") for t in normalize(text).replace("/", " ").split()} - {""}
        numbers = {t for t in tokens if re.search(r"\d", t)}
        return numbers, {t for t in tokens - numbers if re.search(r"[^\W_]", t)}

    numbers, words = split(quote)
    for row in rows:
        row_numbers, row_words = split(row)
        if numbers <= row_numbers and len(words & row_words) * 2 >= len(row_words):
            return True
    return False


def value_in_quote(value_as_printed: str, quote: str) -> bool:
    v = normalize(value_as_printed).lstrip("€ ").strip()
    return bool(v) and v in normalize(quote)


def to_number(value_as_printed: str) -> float | None:
    cleaned = value_as_printed.replace("€", "").replace("EUR", "").replace("million", "").strip()
    return parse_number(cleaned.split()[0]) if cleaned else None


def build_value(
    item: ExtractedItem,
    definition: MetricDefinition,
    pages: dict[int, str],
    statement_values: dict[int, dict[int, set[float]]],
    statement_kind: dict[int, str] | None = None,
    statement_rows: dict[int, list[str]] | None = None,
) -> MetricValue:
    """Parse, sign-normalize, sum and check one extracted item.

    `pages`: page number -> text (plus parsed rows) as shown to the model.
    `statement_values`: page -> year -> set of absolute values in parsed statement rows.
    `statement_kind`: page -> "income_statement" or "balance_sheet" for primary statement pages.
    `statement_rows`: page -> printed table rows of primary statement pages. On these pages a
    quote that is not verbatim must match one row; other pages have no parsed rows to check.
    """
    statement_kind = statement_kind or {}
    issues: list[str] = []
    if not item.found or not item.components:
        return MetricValue(item.metric, item.year, None, item.unit, None, "", [], ["not_found"])

    if "million" not in item.unit.lower() and not re.search(r"(€|\beur)\s?m\b", item.unit.lower()):
        issues.append("wrong_scale")

    total = 0.0
    for c in item.components:
        number = to_number(c.value_as_printed)
        if number is None:
            issues.append("unparseable_value")
            continue
        if definition.sign in {"positive", "expense_positive"}:
            number = abs(number)
        total += number
        if c.page not in pages or not quote_on_page(c.source_text, pages[c.page]):
            issues.append("quote_not_on_page")
        elif normalize(c.source_text) not in normalize(pages[c.page]):
            table_rows = (statement_rows or {}).get(c.page)
            if table_rows and not quote_matches_row(c.source_text, table_rows):
                issues.append("quote_not_on_page")
        if not value_in_quote(c.value_as_printed, c.source_text):
            issues.append("value_not_in_quote")
        kind = statement_kind.get(c.page)
        primary = definition.statement in {"income_statement", "balance_sheet"}
        if kind and primary and kind != definition.statement:
            issues.append("wrong_statement")
        rows = statement_values.get(c.page)
        if rows and abs(number) not in rows.get(item.year, set()):
            issues.append("not_in_statement")

    first = item.components[0]
    return MetricValue(
        metric=item.metric,
        year=item.year,
        value=None if "unparseable_value" in issues else round(total, 4),
        unit=item.unit,
        page=first.page,
        source_text=" / ".join(c.source_text for c in item.components),
        components=list(item.components),
        issues=sorted(set(issues)),
    )


def plausibility(values: Iterable[MetricValue]) -> dict[tuple[str, int], list[str]]:
    """Cross-metric checks per year. Returns issues keyed by (metric, year)."""
    table: dict[int, dict[str, float]] = {}
    for v in values:
        if v.value is not None:
            table.setdefault(v.year, {})[v.metric] = v.value
    issues: dict[tuple[str, int], list[str]] = {}

    def flag(metric: str, year: int, name: str) -> None:
        issues.setdefault((metric, year), []).append(name)

    for year, m in table.items():
        assets = m.get("total_assets")
        if assets is not None:
            if m.get("total_equity", 0) > assets:
                flag("total_equity", year, "equity_above_assets")
            if m.get("cash", 0) > assets:
                flag("cash", year, "cash_above_assets")
            if m.get("financial_debt", 0) + m.get("lease_liabilities", 0) > assets:
                flag("financial_debt", year, "debt_above_assets")
        if "revenue" in m and "ebit" in m and abs(m["ebit"]) > m["revenue"]:
            flag("ebit", year, "ebit_above_revenue")
        pbt, tax = m.get("profit_before_tax"), m.get("income_tax_expense")
        if pbt is not None and tax is not None and pbt > 0 and tax > pbt:
            flag("income_tax_expense", year, "tax_above_profit")
    return issues
