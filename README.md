# eva-agent

[![CI](https://github.com/maxime-grumler/eva-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/maxime-grumler/eva-agent/actions/workflows/ci.yml)

An AI agent that reads annual reports and answers one question: **does this company earn more
than its capital costs?** It finds the numbers in the report, proves where each one comes from,
and calculates **ROIC** and **Economic Value Added (EVA)** for SAP, adidas, Heidelberg Materials
and Beiersdorf (fiscal years 2025 and 2024).

**The one rule:** the AI reads and quotes. It never does the math. Every calculation is plain,
tested Python, and every number can be traced to a page and a sentence in the report.

## The project in one minute

- **The problem.** An annual report has 350 pages. The handful of numbers an EVA analysis needs
  are spread over the income statement, the balance sheet and the notes, sometimes split into
  parts, sometimes with a trap (two lines both called "Income taxes").
- **What the agent does.** It picks about 36 relevant pages, asks the model for 12 numbers per
  year *as printed* with page and quote, and lets Python check every quote against the page
  before a number is used.
- **What comes out.** One page per company: ROIC against the cost of capital, EVA, a bridge from
  reported to adjusted EVA, what the share price assumes about growth, and every input with its
  quote ([example: SAP](reports/gold/sap.md)).
- **How good it is.** 96 of 96 numbers extracted correctly, on four companies. Validation catches
  80 % of deliberately injected errors, and two kinds of error not at all. Details below.

## Results at a glance

![ROIC against WACC for the four companies, 2025](docs/figures/roic_vs_wacc.png)

*Adjusted ROIC (blue) against the cost of capital (WACC, ring) in 2025. The gap between the two
is the return above what investors require; multiplied by the capital it gives EVA.*

| Company | ROIC 2025 | WACC | EVA 2025 (€m) | EVA 2024 (€m) | In plain words |
|---|---:|---:|---:|---:|---|
| Beiersdorf | 19.7 % | 6.9 % | +627 | +641 | Earns almost three times its cost of capital on a small capital base. |
| adidas | 16.6 % | 9.1 % | +698 | +179 | Back to strong value creation after the weak years. |
| SAP | 13.5 % | 8.5 % | +2,629 | +1,291 | Largest value creator; looked negative in 2024 only because of a one-off restructuring. |
| Heidelberg Materials | 10.0 % | 8.3 % | +432 | +336 | Earns its capital costs, but with a thin margin of safety. |

Adjusted figures from the hand-checked inputs ([`reports/gold`](reports/gold)); the extracted
inputs give exactly the same results ([`reports/extraction`](reports/extraction)).

**Three things the analysis shows:**

1. **Adjustments change the story.** SAP's reported EVA for 2024 is −769 million. Most of that is
   a EUR 3.1 billion restructuring charge shown on its own line. Treated as a one-off, EVA is
   +1,291 million. Each adjustment is shown as a separate step in every memo, so it can be
   challenged on its own.
2. **Capital must match profit.** Beiersdorf holds EUR 3.1 billion of securities whose income is
   not in operating profit. Left in capital, ROIC is 12.3 %; taken out, it is 19.7 %.
3. **The market prices growth very differently.** 67 % of SAP's enterprise value is future
   growth value (value beyond today's EVA continued forever). For Beiersdorf it is 13 %.

## How good is the AI?

Measured, not estimated. Full details and caveats: [`docs/evaluation.md`](docs/evaluation.md).

| Test | Result | In plain words |
|---|---|---|
| Extraction of 96 values (12 metrics × 2 years × 4 companies) | **96 / 96 correct**, 0 false alarms | Every number the model read was right, including the company it was not built on. |
| Injected errors (542 broken values, no AI) | **80 % caught** | Wrong units, wrong pages and invented quotes are caught. A number from the wrong line, or a sum with a part missing, is never caught. |
| 32 questions, against a fair RAG baseline | Agent **31 / 32**, plain RAG **17 / 32** | Given the full statements, a model alone answers simple questions. It fails when the method needs numbers from the notes, or across companies. |
| 12 new, harder questions only | Agent **12 / 12**, plain RAG **4 / 12** | Comparisons, break-even margins, growth value: the gap is largest where several steps meet. |

**Held-out company.** Beiersdorf was added after the first evaluation. Extraction and page
selection were not tuned on it, but the PDF parser needed one fix and two method choices were
made after reading its report. That is written down in
[`docs/evaluation.md`](docs/evaluation.md#4-held-out-company-how-blind-is-beiersdorf).

## How it works

```
 annual report (PDF, ~350 pages)
        │
        ▼
 ┌──────────────┐   page text and statement rows, page numbers kept
 │ 1. Ingest    │   stored in Postgres with local embeddings (pgvector)
 └──────┬───────┘
        ▼
 ┌──────────────┐   statement pages + best search hits for each metric
 │ 2. Select    │   → about 36 pages instead of 350
 └──────┬───────┘
        ▼
 ┌──────────────┐   the model returns each number as printed,
 │ 3. Extract   │   with page and verbatim quote (JSON schema)          ← AI
 └──────┬───────┘
        ▼
 ┌──────────────┐   quote on the page? number in the quote? right year,
 │ 4. Validate  │   right statement, right unit, plausible? then sum parts
 └──────┬───────┘
        ▼
 ┌──────────────┐   NOPAT, capital, WACC, ROIC, EVA, adjustments,
 │ 5. Calculate │   momentum, MVA, scenarios — plain tested Python
 └──────┬───────┘
        ├──────────────►  memo: one page per company
        └──────────────►  agent: answers questions with tools only          ← AI
```

The agent has seven tools (search the report, get a validated number, calculate EVA, run a
scenario, compare companies, break-even margin, change between years). It cannot
calculate anything itself.

| Step | Code |
|---|---|
| Parse PDFs, find the statements | [`ingest/pdf.py`](src/eva_agent/ingest/pdf.py) |
| Chunks, embeddings, hybrid search | [`ingest/`](src/eva_agent/ingest), [`db/schema.sql`](src/eva_agent/db/schema.sql) |
| Extraction and validation | [`extract/`](src/eva_agent/extract) |
| Finance | [`finance/`](src/eva_agent/finance), [`analysis.py`](src/eva_agent/analysis.py) |
| Agent and RAG baseline | [`agent/`](src/eva_agent/agent) |
| Evaluation | [`evals/`](src/eva_agent/evals), [`evals/questions.yaml`](evals/questions.yaml), [`data/gold/`](data/gold) |

Further reading: the method and every choice in it ([`docs/methodology.md`](docs/methodology.md)),
engineering decisions ([`docs/decisions.md`](docs/decisions.md)), assumptions with sources
([`config/assumptions.yaml`](config/assumptions.yaml)).

## Glossary

| Term | Meaning |
|---|---|
| **NOPAT** | Net operating profit after taxes: operating profit (EBIT) minus the tax on it. What the business earns before paying its lenders. |
| **Invested capital** | The money investors have put into the operating business: equity plus debt plus leases, minus cash and financial investments. |
| **ROIC** | Return on invested capital: NOPAT divided by invested capital. |
| **WACC** | Weighted average cost of capital: the return shareholders and lenders require, built here from market data with sources. |
| **EVA** | Economic Value Added: NOPAT minus WACC × capital. Positive means the company earns more than its capital costs. |
| **Reported / adjusted** | Reported uses the IFRS figures as printed. Adjusted removes one-offs, capitalizes R&D and removes financial investments, as in Stern Stewart's EVA. |
| **EVA Momentum** | Change in EVA from one year to the next, divided by last year's revenue. A growth measure for value. |
| **MVA** | Market Value Added: what the market pays for the company above the capital invested. |
| **Future growth value** | The part of the company's value that needs EVA to grow; the rest is today's EVA continued forever. |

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

Annual reports are not in the repository. Download them to `data/raw/` under these names:

| Company | File name | Source |
|---|---|---|
| SAP | `SAP-Integrated-Report-2025.pdf` | [SAP Integrated Report 2025](https://www.sap.com/integrated-reports/2025/en.html) |
| SAP | `SAP-Integrated-Report-2024.pdf` | [PDF](https://irpages2.eqs.com/download/companies/sap/Annual%20Reports/DE0007164600-JA-2024-EQ-E-00.pdf) |
| SAP | `SAP-Integrated-Report-2022.pdf` | [PDF](https://irpages2.eqs.com/download/companies/sap/Annual%20Reports/DE0007164600-JA-2022-EQ-E-00.pdf) |
| adidas | `adidas-Annual-Report-2025.pdf` | [PDF](https://report.adidas-group.com/2025/en/_assets/downloads/annual-report-adidas-ar25.pdf) |
| adidas | `adidas-Annual-Report-2024.pdf` | [PDF](https://report.adidas-group.com/2024/en/_assets/downloads/annual-report-adidas-ar24.pdf) |
| Heidelberg Materials | `Heidelberg-Materials-ASR-2025.pdf` | [PDF](https://www.heidelbergmaterials.com/system/files/2026-03/HM_ASR25_en.pdf) |
| Heidelberg Materials | `Heidelberg-Materials-ASR-2024.pdf` | [PDF](https://www.heidelbergmaterials.com/sites/default/files/2025-03/HM_ASR24_en.pdf) |
| Beiersdorf | `Beiersdorf-Annual-Report-2025.pdf` | [PDF](https://reports.beiersdorf.com/annual-report/2025/_assets/downloads/entire-beiersdorf-ar25.pdf) |
| Beiersdorf | `Beiersdorf-Annual-Report-2024.pdf` | [PDF](https://reports.beiersdorf.com/annual-report/2024/_assets/downloads/entire-beiersdorf-ar24.pdf) |

The 2025 reports are analyzed; the older ones are only needed by the tests that check the
prior-year values in [`data/gold/history.csv`](data/gold/history.csv) against their pages.

Commands that need no AI:

```bash
uv run eva ingest                          # parse, embed, store (a few minutes)
uv run eva analyze --source gold           # ROIC and EVA from the hand-checked inputs
uv run eva memo --source gold              # memos to reports/gold
uv run eva eval-faults                     # inject errors, measure what validation catches
```

Commands that call Claude need credentials: `ant auth login`, or `ANTHROPIC_API_KEY` in `.env`
(see `.env.example`; `.env` is git-ignored). They cost money and print their cost.

```bash
uv run eva extract                         # extraction + validation, all companies
uv run eva eval-extraction                 # score against gold (no API call)
uv run eva memo                            # memos from the extracted values
uv run eva ask "Did adidas create value in 2025?"
uv run eva ask "What was SAP's ROIC in 2025?" --rag --company sap
uv run eva eval-qa                         # all questions, plain RAG and agent
```

Without an API key, any model can answer the exported requests. This is how the evaluation in
this repository was run, with Claude Code subagents that had no access to the gold values:

```bash
uv run eva offline-export                  # requests to data/offline/
uv run eva offline-import extraction --model "<model name>"
uv run eva tool get_metric '{"company": "sap", "metric": "cash", "year": 2025}' --question sap-x
uv run eva offline-import qa --model "<model name>"
```

The model is `claude-opus-5-5` by default; set `EVA_MODEL` and `EVA_EFFORT` to compare others.

## Limitations

- Four companies and 96 values: a small sample. 100 % here is no promise for the next report.
- Three EVA adjustments, not Stern Stewart's full set; one WACC per group from industry data.
- Validation does not catch a number from the wrong line or a sum with a missing part.
- Cost and latency are not measured, because the evaluation ran in offline mode.

Full list: [methodology, section 9](docs/methodology.md#9-known-limitations).
