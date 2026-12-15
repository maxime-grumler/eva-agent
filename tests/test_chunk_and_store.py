import os

import psycopg
import pytest

from eva_agent.ingest.chunk import format_value, row_sentence, text_chunks
from eva_agent.ingest.pdf import StatementRow


def test_text_chunks_stay_on_one_page_and_under_limit():
    text = "\n\n".join(["word " * 60] * 10)  # 10 paragraphs of ~300 chars
    chunks = text_chunks(page=12, section="Notes", text=text, max_chars=1000)
    assert len(chunks) > 1
    assert all(c.page == 12 and len(c.content) <= 1000 for c in chunks)


def test_very_long_paragraph_is_split():
    chunks = text_chunks(page=1, section="", text="x " * 2000, max_chars=500)
    assert all(len(c.content) <= 500 for c in chunks)


def test_row_sentence():
    row = StatementRow(211, "Total revenue", "(A.1)", {2025: 36800.0, 2024: 34176.0}, "")
    assert row_sentence("income_statement", row) == (
        "income statement, page 211: Total revenue (notes (A.1)): 2025: 36,800, 2024: 34,176"
    )


def test_format_value_keeps_decimals():
    assert format_value(8975.7) == "8,975.7"
    assert format_value(-3144.0) == "-3,144"


# --- database round trip (needs a running Postgres with pgvector) -------------------------


def _db_available() -> bool:
    from eva_agent.db import database_url

    try:
        psycopg.connect(database_url(), connect_timeout=2).close()
        return True
    except psycopg.OperationalError:
        return False


@pytest.mark.skipif(
    not os.environ.get("CI") and not _db_available(), reason="no Postgres available"
)
def test_schema_and_vector_search_round_trip():
    import numpy as np

    from eva_agent.db import connect, init_schema

    conn = connect()
    init_schema(conn)
    with conn.transaction(force_rollback=True):
        rid = conn.execute(
            "INSERT INTO reports (company, file, sha256, page_count) VALUES ('test', 'x.pdf', 'h', 1) RETURNING id"
        ).fetchone()[0]
        near, far = np.zeros(384, dtype=np.float32), np.zeros(384, dtype=np.float32)
        near[0], far[1] = 1, 1
        for content, vec in [("near", near), ("far", far)]:
            conn.execute(
                "INSERT INTO chunks (report_id, page, section, kind, content, embedding)"
                " VALUES (%s, 1, '', 'text', %s, %s)",
                (rid, content, vec),
            )
        top = conn.execute(
            "SELECT content FROM chunks WHERE report_id = %s ORDER BY embedding <=> %s LIMIT 1",
            (rid, near),
        ).fetchone()[0]
        keyword = conn.execute(
            "SELECT content FROM chunks WHERE report_id = %s"
            " AND tsv @@ to_tsquery('english', 'far')",
            (rid,),
        ).fetchall()
    assert top == "near"
    assert keyword == [("far",)]
