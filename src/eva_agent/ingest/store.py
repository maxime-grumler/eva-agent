"""Write a parsed report into Postgres, and read it back for search."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import psycopg

from eva_agent.ingest.chunk import report_chunks
from eva_agent.ingest.embed import embed_documents, embed_query
from eva_agent.ingest.pdf import parse_report


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ingest(conn: psycopg.Connection, company: str, pdf: Path) -> int:
    """Parse, chunk, embed and store one report. Re-ingesting the same file replaces it."""
    digest = _sha256(pdf)
    report = parse_report(pdf)
    chunks = report_chunks(report)
    vectors = embed_documents([c.content for c in chunks])

    with conn.transaction():
        conn.execute("DELETE FROM reports WHERE company = %s AND sha256 = %s", (company, digest))
        report_id = conn.execute(
            "INSERT INTO reports (company, file, sha256, page_count) VALUES (%s, %s, %s, %s) RETURNING id",
            (company, pdf.name, digest, report.page_count),
        ).fetchone()[0]
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO pages (report_id, number, section, text) VALUES (%s, %s, %s, %s)",
                [(report_id, p.number, p.section, p.text) for p in report.pages],
            )
            statement_of = {p: k for k, pages in report.statement_pages.items() for p in pages}
            cur.executemany(
                "INSERT INTO statement_rows (report_id, statement, page, label, notes, year, value, source_text)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (report_id, statement_of[r.page], r.page, r.label, r.notes, y, v, r.source_text)
                    for p in report.pages
                    for r in p.rows
                    for y, v in r.values.items()
                ],
            )
            cur.executemany(
                "INSERT INTO chunks (report_id, page, section, kind, content, embedding)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (report_id, c.page, c.section, c.kind, c.content, v)
                    for c, v in zip(chunks, vectors, strict=True)
                ],
            )
    return report_id


def latest_report_id(conn: psycopg.Connection, company: str) -> int:
    row = conn.execute(
        "SELECT id FROM reports WHERE company = %s ORDER BY ingested_at DESC LIMIT 1", (company,)
    ).fetchone()
    if row is None:
        raise LookupError(f"no report ingested for '{company}'; run `eva ingest {company}` first")
    return row[0]


@dataclass(frozen=True)
class SearchHit:
    page: int
    section: str
    kind: str
    content: str
    score: float


def search(conn: psycopg.Connection, company: str, query: str, k: int = 8) -> list[SearchHit]:
    """Cosine similarity search over the chunks of the company's latest report."""
    report_id = latest_report_id(conn, company)
    rows = conn.execute(
        "SELECT page, section, kind, content, 1 - (embedding <=> %s) AS score"
        " FROM chunks WHERE report_id = %s ORDER BY embedding <=> %s LIMIT %s",
        (embed_query(query), report_id, embed_query(query), k),
    ).fetchall()
    return [SearchHit(*r) for r in rows]


def page_text(conn: psycopg.Connection, company: str, page: int) -> str:
    report_id = latest_report_id(conn, company)
    row = conn.execute(
        "SELECT text FROM pages WHERE report_id = %s AND number = %s", (report_id, page)
    ).fetchone()
    if row is None:
        raise LookupError(f"page {page} not found")
    return row[0]


__all__ = ["SearchHit", "ingest", "latest_report_id", "page_text", "search"]
