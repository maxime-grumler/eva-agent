"""Split parsed pages into search chunks.

Two kinds:
- text: paragraphs packed into chunks of about `max_chars`, never across pages, so every
  chunk has exactly one page number.
- statement_row: one chunk per parsed statement row, written as a readable sentence. Rows
  are short and precise, which makes them easy to retrieve for questions about a number.
"""

import re
from dataclasses import dataclass

from eva_agent.ingest.pdf import Report, StatementRow


@dataclass(frozen=True)
class Chunk:
    page: int
    section: str
    kind: str
    content: str


def _paragraphs(text: str) -> list[str]:
    # Lines in PDF text are layout lines; join them and split on blank lines or long breaks.
    blocks = re.split(r"\n\s*\n", text)
    return [" ".join(line.strip() for line in b.splitlines() if line.strip()) for b in blocks]


def text_chunks(page: int, section: str, text: str, max_chars: int = 1200) -> list[Chunk]:
    chunks: list[Chunk] = []
    current = ""
    for para in _paragraphs(text):
        if not para:
            continue
        while len(para) > max_chars:  # very long paragraph: hard split at a space
            cut = para.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            if current:
                chunks.append(Chunk(page, section, "text", current))
                current = ""
            chunks.append(Chunk(page, section, "text", para[:cut]))
            para = para[cut:].strip()
        if len(current) + len(para) + 1 > max_chars and current:
            chunks.append(Chunk(page, section, "text", current))
            current = ""
        current = f"{current} {para}".strip()
    if current:
        chunks.append(Chunk(page, section, "text", current))
    return chunks


def format_value(value: float) -> str:
    return f"{value:,.1f}".removesuffix(".0")


def row_sentence(statement: str, row: StatementRow) -> str:
    years = ", ".join(
        f"{y}: {format_value(v)}" for y, v in sorted(row.values.items(), reverse=True)
    )
    notes = f" (notes {row.notes})" if row.notes else ""
    name = statement.replace("_", " ")
    return f"{name}, page {row.page}: {row.label}{notes}: {years}"


def report_chunks(report: Report) -> list[Chunk]:
    statement_of = {p: key for key, pages in report.statement_pages.items() for p in pages}
    chunks: list[Chunk] = []
    for page in report.pages:
        chunks.extend(text_chunks(page.number, page.section, page.text))
        for row in page.rows:
            if row.label:
                chunks.append(
                    Chunk(
                        page.number,
                        page.section,
                        "statement_row",
                        row_sentence(statement_of[page.number], row),
                    )
                )
    return chunks
