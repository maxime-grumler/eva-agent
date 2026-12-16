# eva-agent

[![CI](https://github.com/maxime-grumler/eva-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/maxime-grumler/eva-agent/actions/workflows/ci.yml)

**An AI agent that reads a company's annual report and tells you whether the company really
creates value.**

It does this for SAP, adidas, Heidelberg Materials and Beiersdorf, using their latest annual
reports (fiscal year 2025, published in spring 2026). The AI finds and quotes the numbers. Plain
Python does all the math. Every number can be traced back to a page in the report.

The four companies are just examples: large German companies from different industries, all with
public reports under the same accounting rules (IFRS).

---

## The idea in 30 seconds

A company can show a profit and still destroy value. Why? Because the money it works with is not
free. Shareholders and banks expect a return on it, like rent.

**Economic Value Added (EVA)** is what is left after paying that rent:

![EVA explained with SAP 2025: profit after tax minus a fair return on capital](docs/figures/eva_explained.png)

> SAP earned 7.1 billion euros from its operations in 2025, after tax. The business ties up 52.5
> billion of capital, including 12.9 billion of past R&D that this project counts as an investment.
> Investors expect about 4.5 billion on that. What is left, **2.6 billion, is real value created.**

Calculating this by hand means digging through 350 pages per company. Here an AI does the
digging, and Python checks every quote against the page it cites.

---

## What the agent does

```mermaid
flowchart LR
    A["📄 Report<br/>350 pages"] --> B["🔎 Pick<br/>36 pages"]
    B --> C["🤖 AI quotes<br/>the numbers"]
    C --> D["✅ Python<br/>checks"]
    D --> E["🧮 Python<br/>calculates"]
    E --> F["📝 Memo"]
    E --> G["💬 Agent"]
```

| Step | Who does it | Why |
|---|---|---|
| Read and quote numbers | AI | Good at finding things in long documents |
| Check every quote | Python | A number whose quote is not on the page is rejected |
| All calculations | Python | Same inputs, same result; every step can be tested and traced |

---

## Results

### Who creates value?

![ROIC against WACC for the four companies, 2025](docs/figures/roic_vs_wacc.png)

The **blue dot** is what the company earns on its capital. The **ring** is what its investors
expect. The further blue is to the right of the ring, the more value is created.

| Company | In plain words |
|---|---|
| **Beiersdorf** | Earns almost three times what its capital costs. A very efficient business. |
| **adidas** | Strong again in 2025, after a weak 2024. |
| **SAP** | The largest value creator in euros: 2.6 billion. |
| **Heidelberg Materials** | Earns its capital costs, but only just. Little room for error. |

### Why the numbers in the report are not enough

Unadjusted figures can tell the wrong story. SAP's EVA for 2024 looks negative, but mostly because
of a one-time restructuring. The project corrects for this in the spirit of Stern Stewart's EVA,
and shows every correction as its own step:

![EVA before and after adjustments, SAP 2024](docs/figures/eva_bridge.png)

> **Before adjustments:** SAP destroyed 769 million euros of value in 2024.
> **After adjustments:** SAP created 1.3 billion. Three steps make up the difference of 2.1 billion:
> treating the restructuring (a 3.1 billion charge before tax) as a one-off adds 2.0 billion, taking
> financial investments out of capital adds 0.7 billion, and treating R&D as an investment
> subtracts 0.6 billion.

### What does the stock market expect?

![Share of enterprise value from today's EVA and from expected growth](docs/figures/market_split.png)

Part of a company's value is explained by what it earns today (blue). The rest is a bet on
growth (orange). **Two thirds of SAP's value is a bet on growth. Beiersdorf's price is almost
fully covered by today's earnings.**

All memos, one page per company: [`reports/gold`](reports/gold) ([SAP example](reports/gold/sap.md)).

---

## How good is the AI?

![Correct answers of eva-agent against the same model without tools](docs/figures/ai_results.png)

- **Reading numbers: 96 out of 96 correct.** Including Beiersdorf, a company added later to test
  the pipeline on a report it was not built on.
- **Answering questions: 31 out of 32 with tools, 17 out of 32 without.** Without tools, the same
  model sees the income statement, the balance sheet and search hits from the report. In 9 of its 15
  misses, numbers it needed from the notes were not in what it saw; in the other 6 it worked with a
  different or incomplete set of inputs. So the gain comes from access to checked inputs, not from
  better arithmetic.
- **Honest weak spot:** if the AI took a number from the wrong line of a table, the checks would
  not notice. This was found by breaking 542 numbers on purpose: 80 % of the errors are caught,
  wrong lines and sums with a missing part never.

How this was measured: [methodology, section 5](docs/methodology.md#5-how-the-ai-was-tested).

---

## Words used here

| Term | Meaning |
|---|---|
| **NOPAT** | Operating profit after tax. What the business earns before paying its lenders. |
| **Capital** | The money investors have put into the business: equity plus debt, minus spare cash and financial investments. |
| **ROIC** | Return on capital: NOPAT ÷ capital. |
| **WACC** | Cost of capital: the return investors expect. Built here from market data, every input with a source. |
| **EVA** | NOPAT − WACC × capital. Above zero means value is created. |
| **Adjusted** | Corrected for one-offs, R&D treated as an investment, financial investments removed. |
| **EVA Momentum** | How much EVA grew, relative to revenue. |
| **MVA** | What the market pays for a company above the capital invested in it. |

---

**More:** [a full one-page analysis (SAP)](reports/gold/sap.md) ·
[how everything is calculated](docs/methodology.md) · [the code](src/eva_agent)

---

<details>
<summary><b>Run it yourself</b></summary>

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

The 2025 reports are analyzed; the older ones are only needed for the prior-year values in
[`data/gold/history.csv`](data/gold/history.csv) and the tests that check them.

Without AI:

```bash
uv run eva ingest                          # parse, embed, store (a few minutes)
uv run eva analyze --source gold           # ROIC and EVA from the hand-checked inputs
uv run eva memo --source gold              # memos to reports/gold
uv run eva eval-faults                     # break numbers on purpose, measure what the checks catch
uv run python scripts/make_figures.py      # redraw the figures in this README
```

With Claude (needs `ant auth login`, or `ANTHROPIC_API_KEY` in `.env`, which is git-ignored;
these commands cost money and print their cost):

```bash
uv run eva extract                         # AI extraction + checks, all companies
uv run eva eval-extraction                 # score against the reference numbers
uv run eva ask "Did adidas create value in 2025?"
uv run eva eval-qa                         # all questions, plain RAG and agent
```

Without an API key, any model can answer exported requests. The evaluation in this repository
was run this way, with Claude Code subagents that could not see the reference numbers:

```bash
uv run eva offline-export                  # requests to data/offline/
uv run eva offline-import extraction --model "<model name>"
uv run eva tool get_metric '{"company": "sap", "metric": "cash", "year": 2025}' --question sap-x
uv run eva offline-import qa --model "<model name>"
```

The model is `claude-opus-5-5` by default; set `EVA_MODEL` and `EVA_EFFORT` to compare others.

</details>

<details>
<summary><b>Limitations</b></summary>

- Four companies and 96 numbers are a small sample. 100 % here is no promise for the next report.
- Three EVA adjustments, not Stern Stewart's full set; one cost of capital per group.
- The checks do not catch a number from the wrong line or a sum with a missing part.
- Cost and speed of the AI are not measured, because the evaluation ran in offline mode.

Full list: [methodology](docs/methodology.md#6-limitations).

</details>

---

<sub>EVA® is a registered trademark of Stern Stewart & Co. This is an independent learning
project based on public reports. It is not affiliated with or endorsed by Stern Stewart or any
company analyzed, and it is not investment advice.</sub>
