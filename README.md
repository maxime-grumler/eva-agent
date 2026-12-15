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
| Tests | 161 pass locally, including one per gold value against its PDF page; CI runs all that do not need the PDFs |

Measured with Claude Opus 5.5, offline mode (see below), on 15 Dec 2026.
Full tables: [`data/results/eval_extraction.md`](data/results/eval_extraction.md),
[`data/results/eval_qa.md`](data/results/eval_qa.md).

| Measure | Result |
|---|---|
| Extraction accuracy vs gold | 60 of 60 values correct (SAP 20/20, adidas 20/20, Heidelberg Materials 20/20) |
| Values passing validation | 60 of 60; no wrong value occurred, so the error catch rate is not measured |
| ROIC and EVA from extracted values | identical to the gold-based table above ([`reports/extraction`](reports/extraction)) |
| Plain RAG, 20 fixed questions | 5 of 20 correct |
| Agent with tools, same questions | 18 of 20 correct, 1.1 tool calls per question |
| Cost and latency per report or question | not measured: offline mode runs inside a Claude Code session, which reports no per-call usage |

By question type (correct / asked):

| | lookup | notes lookup | calculation | scenario | multi-step |
|---|---:|---:|---:|---:|---:|
| Plain RAG | 4/4 | 1/4 | 0/7 | 0/3 | 0/2 |
| Agent | 4/4 | 4/4 | 7/7 | 3/3 | 0/2 |

What the numbers say:

- **Plain RAG finds single printed numbers but fails as soon as a number must be combined.** For
  13 questions the retrieved passages did not hold all inputs, so it answered "not available"
  (correct behaviour, but no answer). Two answers were wrong: SAP's financial debt at nominal
  instead of carrying amount, and an EBIT change derived from other lines.
- **The agent fails exactly where its tools end.** The two misses are "by how much did X change
  from 2024 to 2025": no tool returns a difference, and the agent is told never to calculate.
  It reported both values instead. A `compare_metric` tool would close this gap.
- **Caveats.** The gold values were drafted with Claude (statement values by the deterministic
  parser, note values read from the PDF) and then checked twice: by hand against the PDFs by
  the author, and by a test that finds every value and its components on the cited page. The
  extraction subagents never saw the gold files. 60/60 also means the validator's ability to
  catch errors is still untested on real mistakes; the unit tests cover it with constructed ones.

**Offline mode.** The pipeline normally calls the Claude API. Without an API key,
`eva offline-export` writes every request to `data/offline/` exactly as the API would receive
it. Here, fresh Claude Code subagents answered them (one per company for extraction, one for
the RAG questions, one acting as the agent through `eva tool`), with no access to gold values.
`eva offline-import` then ran the unchanged Python validation and grading. Any other model can
answer the same files.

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

Without an API key (any model answers the exported requests):

```bash
uv run eva offline-export                  # requests to data/offline/
uv run eva offline-import extraction --model "<model name>"
uv run eva tool get_metric '{"company": "sap", "metric": "cash", "year": 2025}' --question sap-x
uv run eva offline-import qa --model "<model name>"
```

The model is `claude-opus-5-5` by default; set `EVA_MODEL` and `EVA_EFFORT` to compare others.

## Limitations

See [methodology, section 7](docs/methodology.md#7-known-limitations). In short: reported IFRS
figures with no analyst adjustments, one group WACC from industry inputs, effective tax rate,
two fiscal years per report, and three companies: a small sample for accuracy figures.
