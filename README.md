# eva-agent

[![CI](https://github.com/maxime-grumler/eva-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/maxime-grumler/eva-agent/actions/workflows/ci.yml)

**An AI agent that reads annual reports and calculates whether a company creates value.**

The goal of this project is to find out how well an AI agent can do financial analysis and how well
its results can be checked. The example used here is Economic Value Added (EVA), a metric that shows
whether a company earns more than its capital costs. The numbers for it are spread across long annual
reports, so it is a good test for an AI agent.

The AI finds the numbers in the report and quotes them with the page. Python checks the quotes and
does all the calculations.

The project uses the 2025 annual reports of SAP, adidas, Heidelberg Materials and Beiersdorf. These
are just examples of large German companies from different industries that all report under the same
accounting rules (IFRS).

---

## What is EVA?

A company can show a profit and still destroy value, because the money it works with is not free.
Shareholders and banks expect a return on it, similar to rent. **Economic Value Added (EVA)** is the
profit that is left after paying this rent:

![EVA explained with SAP 2025: profit after tax minus a fair return on capital](docs/figures/eva_explained.png)

> SAP earned 7.1 billion euros from its operations in 2025, after tax. The business uses 52.5
> billion of capital, including 12.9 billion of past R&D that this project counts as an investment.
> Investors expect a return of about 4.5 billion on that, so the EVA is **2.6 billion**.

To calculate this by hand, you would have to search through about 350 pages per company.

---

## What the agent does

```mermaid
flowchart LR
    A["Report<br/>350 pages"] --> B["Pick<br/>36 pages"]
    B --> C["AI quotes<br/>the numbers"]
    C --> D["Python<br/>checks"]
    D --> E["Python<br/>calculates"]
    E --> F["Memo"]
    E --> G["Agent"]
```

| Step | Who does it | Why |
|---|---|---|
| Read and quote numbers | AI | Works well for finding numbers in long documents |
| Check every quote | Python | A number whose quote is not on the page is rejected |
| All calculations | Python | The same inputs always give the same result and every step can be tested |

---

## Results

### Which companies create value?

![ROIC against WACC for the four companies, 2025](docs/figures/roic_vs_wacc.png)

The **blue dot** is the return the company earns on its capital. The **ring** is the return its
investors expect. If the dot is to the right of the ring, the company creates value.

| Company | Result for 2025 |
|---|---|
| **Beiersdorf** | Earns almost three times its cost of capital. |
| **adidas** | Clearly above its cost of capital and much better than in 2024. |
| **SAP** | Has the highest EVA in euros (2.6 billion). |
| **Heidelberg Materials** | Earns slightly more than its cost of capital. |

### Why adjustments are needed

Without adjustments the result can be misleading. SAP's EVA for 2024 is negative, but mostly because
of a one-time restructuring. The project adjusts for this based on the idea of Stern Stewart's EVA
and shows each adjustment as a separate step:

![EVA before and after adjustments, SAP 2024](docs/figures/eva_bridge.png)

> **Before adjustments:** SAP's EVA in 2024 is -769 million euros.
> **After adjustments:** It is +1.3 billion. Treating the restructuring (3.1 billion before tax) as a
> one-off adds 2.0 billion. Taking financial investments out of capital adds 0.7 billion. Treating
> R&D as an investment subtracts 0.6 billion.

### What does the stock market expect?

![Share of enterprise value from today's EVA and from expected growth](docs/figures/market_split.png)

One part of a company's market value is explained by its capital and today's EVA (blue). The rest is
growth that investors expect in the future (orange). For SAP this is about two thirds of the value,
for Beiersdorf only 13 %.

There is a one-page memo for each company in [`reports/gold`](reports/gold)
([SAP example](reports/gold/sap.md)).

---

## How well does the AI work?

![Correct answers of eva-agent against the same model without tools](docs/figures/ai_results.png)

- **Reading numbers:** 96 out of 96 were correct. This includes Beiersdorf, which was added later to
  test the pipeline on a new report.
- **Answering questions:** The agent with tools got 31 out of 32 right, the same model without tools
  17 out of 32. Without tools, the model only sees the income statement, the balance sheet and search
  results from the report. In 9 of its 15 wrong answers, numbers from the notes were missing. In the
  other 6 it used different or incomplete inputs. The agent is better because it has access to
  checked numbers, not because it calculates better.
- **Catching errors:** 542 numbers were changed on purpose to test the checks, and 80 % of these
  errors were caught. The checks never notice if a number comes from the wrong line of a table or if
  part of a sum is missing. This is the main weakness.

More details are in the [methodology, section 5](docs/methodology.md#5-how-the-ai-was-tested).

---

## Terms

| Term | Meaning |
|---|---|
| **NOPAT** | Operating profit after tax, before interest is paid. |
| **Capital** | Money invested in the business (equity plus debt, minus cash and financial investments). |
| **ROIC** | Return on capital (NOPAT ÷ capital). |
| **WACC** | Cost of capital, meaning the return investors expect. Calculated from market data with a source for every input. |
| **EVA** | NOPAT − WACC × capital. If it is above zero, the company creates value. |
| **Adjusted** | One-offs and financial investments are removed and R&D is treated as an investment. |
| **EVA Momentum** | Change in EVA relative to the revenue of the year before. |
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

Only the 2025 reports are analyzed. The older ones are needed for the prior-year values in
[`data/gold/history.csv`](data/gold/history.csv) and the tests that check them.

Without AI:

```bash
uv run eva ingest                          # parse, embed and store (a few minutes)
uv run eva analyze --source gold           # ROIC and EVA from the hand-checked inputs
uv run eva memo --source gold              # memos to reports/gold
uv run eva eval-faults                     # change numbers on purpose and test the checks
uv run python scripts/make_figures.py      # redraw the figures in this README
```

With Claude (needs `ant auth login` or an `ANTHROPIC_API_KEY` in `.env`). These commands cost money
and print their cost:

```bash
uv run eva extract                         # AI extraction + checks, all companies
uv run eva eval-extraction                 # score against the reference numbers
uv run eva ask "Did adidas create value in 2025?"
uv run eva eval-qa                         # all questions, plain RAG and agent
```

Without an API key, any model can answer exported requests. The evaluation in this repository
was run this way with Claude Code subagents that could not see the reference numbers:

```bash
uv run eva offline-export                  # requests to data/offline/
uv run eva offline-import extraction --model "<model name>"
uv run eva tool get_metric '{"company": "sap", "metric": "cash", "year": 2025}' --question sap-x
uv run eva offline-import qa --model "<model name>"
```

The model is `claude-opus-5-5` by default. Set `EVA_MODEL` and `EVA_EFFORT` to compare others.

</details>

<details>
<summary><b>Limitations</b></summary>

- Four companies and 96 numbers are a small sample. Other reports could still lead to errors.
- Only three EVA adjustments are used, and each group has one cost of capital.
- The checks do not catch a number from the wrong line or a sum with a missing part.
- Cost and speed of the AI are not measured, because the evaluation ran in offline mode.

Full list: [methodology](docs/methodology.md#6-limitations).

</details>

---

<sub>EVA® is a registered trademark of Stern Stewart & Co. This is an independent learning
project based on public reports. It is not affiliated with or endorsed by Stern Stewart or any
company analyzed. It is not investment advice.</sub>
