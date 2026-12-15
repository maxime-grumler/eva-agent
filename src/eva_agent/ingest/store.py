"""Write a parsed report into Postgres, and read it back for search."""

import hashlib
import re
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


_STOPWORDS = {
    "the",
    "and",
    "for",
    "from",
    "with",
    "this",
    "that",
    "are",
    "was",
    "were",
    "not",
    "including",
    "plus",
    "only",
    "also",
    "into",
    "its",
    "their",
    "which",
    "what",
    "how",
    "than",
    "then",
}


def _words(text: str) -> list[str]:
    words = []
    for w in re.findall(r"[A-Za-z][A-Za-z0-9]{1,}", text.lower()):
        if w not in _STOPWORDS and w not in words:
            words.append(w)
    return words


def phrases_query(phrases: list[str]) -> str:
    """OR of AND-phrases: ["Lease liabilities", "R&D"] -> "(lease & liabilities) | (r & d)"."""
    parts = []
    for phrase in phrases:
        kept = _words(phrase)
        # Drop phrases that lose words to tokenization ("R&D expenses" would become just
        # "expenses" and match half the report).
        tokens = [t for t in re.findall(r"[A-Za-z0-9]+", phrase.lower()) if t not in _STOPWORDS]
        if kept and len(kept) == len(tokens):
            parts.append(" & ".join(kept))
    return " | ".join(f"({p})" for p in parts)


def _fulltext(conn: psycopg.Connection, report_id: int, sql_query: str, fn: str, pool: int) -> list:
    return conn.execute(
        f"SELECT id FROM chunks WHERE report_id = %s AND tsv @@ {fn}('english', %s)"
        f" ORDER BY ts_rank_cd(tsv, {fn}('english', %s), 32) DESC LIMIT %s",
        (report_id, sql_query, sql_query, pool),
    ).fetchall()


def search(
    conn: psycopg.Connection,
    company: str,
    query: str,
    k: int = 8,
    pool: int = 50,
    keywords: list[str] | None = None,
) -> list[SearchHit]:
    """Hybrid search: vector similarity and full-text rank, merged by reciprocal rank fusion.

    Dense embeddings find paraphrases; keywords find a term that appears once inside a
    paragraph about something else (Heidelberg Materials states its R&D expense in a note on
    intangible assets, which pure vector search ranks below 20 other chunks).

    `keywords`: phrases that must appear (any of them). Without it, all words of the query
    must appear; if nothing matches, any word may.
    """
    report_id = latest_report_id(conn, company)
    dense = conn.execute(
        "SELECT id FROM chunks WHERE report_id = %s ORDER BY embedding <=> %s LIMIT %s",
        (report_id, embed_query(query), pool),
    ).fetchall()
    if keywords:
        sparse = _fulltext(conn, report_id, phrases_query(keywords), "to_tsquery", pool)
    else:
        sparse = _fulltext(conn, report_id, query, "websearch_to_tsquery", pool)
        if not sparse and _words(query):
            sparse = _fulltext(conn, report_id, " | ".join(_words(query)), "to_tsquery", pool)
    scores: dict[int, float] = {}
    for ranking in (dense, sparse):
        for rank, (chunk_id,) in enumerate(ranking):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (60 + rank)
    top = sorted(scores, key=scores.get, reverse=True)[:k]
    if not top:
        return []
    rows = {
        r[0]: r[1:]
        for r in conn.execute(
            "SELECT id, page, section, kind, content FROM chunks WHERE id = ANY(%s)", (top,)
        ).fetchall()
    }
    return [SearchHit(*rows[i], score=scores[i]) for i in top]


def page_text(conn: psycopg.Connection, company: str, page: int) -> str:
    report_id = latest_report_id(conn, company)
    row = conn.execute(
        "SELECT text FROM pages WHERE report_id = %s AND number = %s", (report_id, page)
    ).fetchone()
    if row is None:
        raise LookupError(f"page {page} not found")
    return row[0]


__all__ = ["SearchHit", "ingest", "latest_report_id", "page_text", "search"]
