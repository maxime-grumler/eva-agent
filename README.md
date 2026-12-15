# eva-agent

An AI agent that reads annual reports and calculates **ROIC** and **Economic Value Added (EVA)**,
with every input traceable to a page and a quote in the source report.

**Design rule:** the LLM finds and quotes numbers. It never does the math.
All calculations are plain Python with unit tests.

> Status: work in progress. First company: SAP SE (IFRS, fiscal years 2025 and 2024).

## How it works

1. **Ingest:** parse the annual report PDF, keep page numbers, detect the primary financial statements.
2. **Extract:** an LLM extracts 10 metrics into a validated schema. Each value has unit, year,
   source page and the exact source text.
3. **Validate:** deterministic checks (value appears in the quoted text, balance sheet balances,
   unit and scale are plausible).
4. **Calculate:** NOPAT, invested capital, ROIC and EVA in `src/eva_agent/finance`.
5. **Ask:** an agent with the tools `search_report`, `get_metric`, `calculate_eva` and `run_scenario`.

Assumptions (WACC, tax rate) live in [`config/assumptions.yaml`](config/assumptions.yaml),
each with a source and a rationale. The method is documented in [`docs/methodology.md`](docs/methodology.md).

## Results

Numbers are filled in only after they are measured. Nothing here is estimated.

| Measure | Value |
|---|---|
| Extraction accuracy (vs. hand-checked values) | _not measured yet_ |
| Cost per report | _not measured yet_ |
| Agent vs. plain RAG on the fixed question set | _not measured yet_ |

## Setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env   # add your own ANTHROPIC_API_KEY
uv run pytest
```

Database: either a local Postgres with pgvector, or `docker compose up -d`.

## Data

Annual report PDFs are not part of this repository. Download them from the company's
investor relations page and place them in `data/raw/`.
