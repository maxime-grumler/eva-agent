# eva-agent

An AI agent that reads annual reports and calculates **ROIC** and **Economic Value Added (EVA)**
for SAP, adidas and Heidelberg Materials (fiscal years 2025 and 2024). Every input is traceable
to a page and a verbatim quote in the report.

**Design rule:** the LLM finds and quotes numbers. It never does the math. Every calculation is
plain Python with unit tests, and every assumption has a source.

## How it works

```
annual report PDF
  │  ingest     PyMuPDF: page text, statement rows rebuilt from word positions, page numbers kept
  ▼
Postgres + pgvector
  │  search     hybrid: local embeddings (bge-small) + full-text, reciprocal rank fusion
  ▼
extract         Claude returns 10 metrics × 2 years as printed, with page and quote (JSON schema)
  │  validate   Python: quote on page, number in quote, right year column, right statement,
  ▼             unit, plausibility; then parses, signs and sums the components
analysis        NOPAT, invested capital, WACC (CAPM, sourced inputs), ROIC, EVA, scenarios
  │
  ├── memo      one page per company: ROIC vs WACC, EVA bridge, drivers, every input with its quote
  └── agent     tools: search_report, get_metric, calculate_eva, run_scenario
```

| Step | Code |
|---|---|
| Parse PDFs, find the primary statements | [`ingest/pdf.py`](src/eva_agent/ingest/pdf.py) |
| Chunks, embeddings, hybrid search | [`ingest/`](src/eva_agent/ingest), [`db/schema.sql`](src/eva_agent/db/schema.sql) |
| LLM extraction and deterministic validation | [`extract/`](src/eva_agent/extract) |
| Finance: NOPAT, IC, ROIC, EVA, WACC, scenarios | [`finance/`](src/eva_agent/finance), [`analysis.py`](src/eva_agent/analysis.py) |
| Agent and plain RAG baseline | [`agent/`](src/eva_agent/agent) |
| Evaluation | [`evals/`](src/eva_agent/evals), [`evals/questions.yaml`](evals/questions.yaml), [`data/gold/`](data/gold) |

Method and every choice in it: [`docs/methodology.md`](docs/methodology.md).
Engineering decisions and why: [`docs/decisions.md`](docs/decisions.md).
Assumptions with sources: [`config/assumptions.yaml`](config/assumptions.yaml).

## Value creation from the hand-checked inputs

These numbers come from the 60 hand-checked input values in [`data/gold`](data/gold) and the
finance code, without any LLM. Full one-page memos: [`reports/gold`](reports/gold).

| Company | Year | NOPAT | Capital base | ROIC | WACC | EVA |
|---|---|---:|---:|---:|---:|---:|
| SAP | 2025 | 6,860 | 45,589 | 15.0 % | 8.5 % | +2,982 |
| SAP | 2024 | 3,085 | 46,849 | 6.6 % | 8.5 % | −886 |
| adidas | 2025 | 1,556 | 9,530 | 16.3 % | 9.1 % | +684 |
| adidas | 2024 | 983 | 8,999 | 10.9 % | 9.1 % | +164 |
| Heidelberg Materials | 2025 | 2,317 | 24,868 | 9.3 % | 8.3 % | +261 |
| Heidelberg Materials | 2024 | 2,014 | 24,951 | 8.1 % | 8.2 % | −43 |

EUR millions. 2025 uses average capital, 2024 closing capital (only two balance sheets per
report). Cross-check: Heidelberg Materials reports its own invested capital of 24,601 for 2025
(page 58); the definition here gives 24,785.

## Evaluation results

Numbers are filled in only after they are measured. Nothing here is estimated.

Measured without an LLM:

| Measure | Result |
|---|---|
| Gold source pages contained in the pages sent to the model | 60 of 60 values (tuned on these reports, so in-sample) |
| Validator false alarms on the 60 correct gold values | 0 |
| Tests | 100 pass locally; CI runs all that do not need the report PDFs |

Measured with Claude (`eva extract`, `eva eval-extraction`, `eva eval-qa`):

| Measure | Result |
|---|---|
| Extraction accuracy vs gold (60 values) | _not measured yet_ |
| Wrong values caught by validation | _not measured yet_ |
| Cost per report | _not measured yet_ |
| Plain RAG vs agent, 20 fixed questions: accuracy | _not measured yet_ |
| Plain RAG vs agent: cost and latency per question | _not measured yet_ |

## Setup

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and Postgres with pgvector.

```bash
uv sync
uv run pytest
```

Database, either way:

```bash
docker compose up -d                       # then DATABASE_URL=postgresql://eva:eva@localhost:5432/eva_agent
brew install postgresql@18 pgvector        # or locally, then: createdb eva_agent
```

Annual reports are not in the repository. Download them to `data/raw/`:

| Company | File name | Source |
|---|---|---|
| SAP | `SAP-Integrated-Report-2025.pdf` | [SAP Integrated Report 2025](https://www.sap.com/integrated-reports/2025/en.html) |
| adidas | `adidas-Annual-Report-2025.pdf` | [adidas Annual Report 2025 (PDF)](https://report.adidas-group.com/2025/en/_assets/downloads/annual-report-adidas-ar25.pdf) |
| Heidelberg Materials | `Heidelberg-Materials-ASR-2025.pdf` | [Heidelberg Materials Annual and Sustainability Report 2025 (PDF)](https://www.heidelbergmaterials.com/system/files/2026-03/HM_ASR25_en.pdf) |

Commands:

```bash
uv run eva ingest                          # parse, embed, store (about 2 minutes)
uv run eva analyze --source gold           # ROIC and EVA from the hand-checked inputs
uv run eva memo --source gold              # memos to reports/gold
```

Commands that call Claude need credentials: `ant auth login`, or `ANTHROPIC_API_KEY` in `.env`
(see `.env.example`; `.env` is git-ignored). They cost money and print their cost.

```bash
uv run eva extract                         # LLM extraction + validation, all companies
uv run eva eval-extraction                 # score against gold (no API call)
uv run eva memo                            # memos from the extracted values
uv run eva ask "Did adidas create value in 2025?"
uv run eva ask "What was SAP's ROIC in 2025?" --rag --company sap
uv run eva eval-qa                         # 20 questions, plain RAG and agent
```

The model is `claude-opus-5-5` by default; set `EVA_MODEL` and `EVA_EFFORT` to compare others.

## Limitations

See [methodology, section 7](docs/methodology.md#7-known-limitations). In short: reported IFRS
figures with no analyst adjustments, one group WACC from industry inputs, effective tax rate,
two fiscal years per report, and gold values that are one person's careful reading of the
reports (`status: draft` until checked a second time).
