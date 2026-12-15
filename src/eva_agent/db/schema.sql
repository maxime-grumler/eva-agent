-- eva-agent schema. Idempotent: safe to run on every start.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS reports (
    id          SERIAL PRIMARY KEY,
    company     TEXT NOT NULL,
    file        TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    page_count  INTEGER NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company, sha256)
);

CREATE TABLE IF NOT EXISTS pages (
    report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    number    INTEGER NOT NULL,
    section   TEXT NOT NULL,
    text      TEXT NOT NULL,
    PRIMARY KEY (report_id, number)
);

-- Rows of the primary statements, parsed deterministically (no LLM).
CREATE TABLE IF NOT EXISTS statement_rows (
    id          SERIAL PRIMARY KEY,
    report_id   INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    statement   TEXT NOT NULL,
    page        INTEGER NOT NULL,
    label       TEXT NOT NULL,
    notes       TEXT NOT NULL,
    year        INTEGER NOT NULL,
    value       DOUBLE PRECISION NOT NULL,
    source_text TEXT NOT NULL
);

-- Search units: text passages and statement rows, each with its page.
CREATE TABLE IF NOT EXISTS chunks (
    id        SERIAL PRIMARY KEY,
    report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    page      INTEGER NOT NULL,
    section   TEXT NOT NULL,
    kind      TEXT NOT NULL CHECK (kind IN ('text', 'statement_row')),
    content   TEXT NOT NULL,
    embedding vector(384) NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_report_idx ON chunks (report_id);
-- Full-text index for the keyword half of hybrid search.
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS tsv tsvector
    GENERATED ALWAYS AS (to_tsvector('english', content)) STORED;
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);

-- One extraction or evaluation run: which method, which model, what it cost.
CREATE TABLE IF NOT EXISTS runs (
    id            SERIAL PRIMARY KEY,
    kind          TEXT NOT NULL,
    company       TEXT NOT NULL,
    model         TEXT,
    started_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd      DOUBLE PRECISION NOT NULL DEFAULT 0,
    details       JSONB NOT NULL DEFAULT '{}'
);

-- Extracted metric values with their evidence and validation result.
CREATE TABLE IF NOT EXISTS metrics (
    id          SERIAL PRIMARY KEY,
    run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    company     TEXT NOT NULL,
    metric      TEXT NOT NULL,
    year        INTEGER NOT NULL,
    value       DOUBLE PRECISION,
    unit        TEXT,
    page        INTEGER,
    source_text TEXT,
    valid       BOOLEAN NOT NULL,
    issues      JSONB NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS metrics_lookup_idx ON metrics (company, metric, year);
