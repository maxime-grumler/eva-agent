# Evaluation

What was measured, how, and what it does and does not show. Numbers appear here only after they
were measured; the raw tables are in [`data/results`](../data/results).

## 1. Extraction: does the model read the right numbers?

**Setup.** For each company the model receives about 36 selected pages and must return 12
metrics for two years, each with page and verbatim quote (24 values per company). Python then
validates and sums the values. The result is compared with 96 hand-checked gold values
([`data/gold`](../data/gold)).

**Result (second evaluation, 15 Dec 2026, Claude Opus 5.5, offline mode):**

| Company | Correct | Passed validation | False alarms |
|---|---:|---:|---:|
| SAP | 24/24 | 24/24 | 0 |
| adidas | 24/24 | 22/24 | 0 |
| Heidelberg Materials | 24/24 | 24/24 | 0 |
| Beiersdorf (held out) | 24/24 | 22/24 | 0 |

The four values that did not pass are "not found" for a one-off line that adidas and Beiersdorf
do not have; that is the correct answer. ROIC and EVA from the extracted values are identical to
those from the gold values ([`reports/extraction`](../reports/extraction)).

**One bug this run found.** The first import flagged 22 of Heidelberg Materials' correct values
as "wrong scale": the report prints "€m", and the unit pattern did not accept it. The pattern was
fixed and tested, and the same model answers were imported again without a new model call.
Before the fix the run showed 100 % correct but 8 % accepted for Heidelberg Materials.

## 2. Validation: what errors would it catch?

With zero wrong values in the extraction, the runs say nothing about how well validation
catches mistakes. So the typical mistakes are injected on purpose: each gold value is broken in
one way and run through the unchanged validation (`uv run eva eval-faults`, no LLM).

| Fault | What it simulates | Caught |
|---|---|---:|
| thousands | value in EUR thousands | 92/92 (100 %) |
| wrong_unit | unit "€ billions" | 92/92 (100 %) |
| invented_quote | quote not on the page | 92/92 (100 %) |
| wrong_page | right number, wrong page cited | 88/92 (96 %) |
| other_year | prior-year column | 70/92 (76 %) |
| wrong_line | number from the neighbouring row of the same statement | 0/66 (0 %) |
| missing_part | only current, not current + non-current | 0/16 (0 %) |
| **All** | | **434/542 (80 %)** |

**What this means.** Validation reliably catches format errors and invented evidence. It cannot
catch a number that really is printed on the cited page in the cited year, but on the wrong
line, or a sum with a part missing. Those errors look correct to every check that does not know
the meaning of the line. A label check (does the quoted line contain the expected words?) would
close part of this gap; it is not built, because it would be tuned on the same reports.
`other_year` is missed when a notes quote contains both years' numbers.

## 3. Questions: plain RAG against the agent with tools

**First evaluation (v1, 20 questions, three companies, unadjusted EVA).** Kept unchanged in
[`data/results/v1`](../data/results/v1).

| | lookup | notes lookup | calculation | scenario | multi-step | All |
|---|---:|---:|---:|---:|---:|---:|
| Plain RAG | 4/4 | 1/4 | 0/7 | 0/3 | 0/2 | 5/20 |
| Agent | 4/4 | 4/4 | 7/7 | 3/3 | 0/2 | 18/20 |

The agent's two misses were "by how much did X change": no tool returned a difference, and the
agent is told never to calculate. A `calculate_change` tool was added afterwards.

**Why this comparison was not fair yet, and what changed.** The v1 RAG baseline saw only 8
retrieved passages. It answered "not available" for 13 questions because the passages did not
hold all inputs, so the comparison partly measured retrieval, not reasoning. The v2 baseline
always receives the full statement pages of every company asked about, plus the prior-year and
market values the agent's tools use. The v2 question set adds 12 harder questions: comparisons
across companies, break-even margins, EVA Momentum, future growth value, single adjustment
steps, and four on the held-out company. Expected answers are computed by the same finance code
from the gold values.

**Second evaluation (v2, 15 Dec 2026, Claude Opus 5.5, offline mode, 32 questions).** Full table
and every wrong answer: [`data/results/eval_qa.md`](../data/results/eval_qa.md).

| | Questions from v1 (20) | New questions (12) | All (32) |
|---|---:|---:|---:|
| Plain RAG, stronger baseline | 13/20 | 4/12 | 17/32 |
| Agent with tools | 19/20 | 12/12 | 31/32 |

By question type (correct / asked):

| | lookup | notes lookup | calculation | scenario | multi-step | comparison | goal seek | valuation | held out |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Plain RAG | 4/4 | 2/4 | 4/8 | 1/3 | 2/2 | 0/2 | 1/2 | 1/3 | 2/4 |
| Agent | 4/4 | 4/4 | 7/8 | 3/3 | 2/2 | 2/2 | 2/2 | 3/3 | 4/4 |

What the numbers say:

- **A fairer baseline closes much of the gap on simple questions.** With the full statement pages,
  plain RAG went from 5/20 to 13/20 on the same questions, and now also gets the "change"
  questions right. So about half of the v1 gap was retrieval, not reasoning.
- **It still fails where the method needs numbers from the notes.** Financial debt without
  leases, lease liabilities and non-operating investments are in the notes, not in the
  statements. Without them the model either says "not available" (6 of SAP's 10 questions) or
  builds its own capital definition, which lands close but outside the tolerance (Beiersdorf
  ROIC 19.4 % instead of 19.65 %, Heidelberg Materials future growth share 34.1 % instead of
  33.7 %). The comparison across all four companies failed for that reason.
- **The agent's one miss is a missing tool, again.** adidas-ic asks for capital *before*
  adjustments; no tool returns that figure, so the agent gave the adjusted 9,943 instead of
  10,062 and flagged its doubt in the answer. A field for reported capital in `calculate_eva`
  would close it.
- **Caveats.** The new tools (`compare_companies`, `breakeven_margin`, `calculate_change`) were
  added after v1, knowing which questions failed, so the agent's v1-question score is no longer
  a blind number. RAG answers were written by three subagents, one per group of companies,
  each told to treat every question on its own.

## 4. Held-out company: how blind is Beiersdorf?

Beiersdorf was added after the first evaluation to test the pipeline on a report it was not
built on. Honestly:

- **Blind:** page selection and search were not tuned on it. Every gold page was in the pages
  sent to the model on the first try, and the extraction was 24/24.
- **Not blind:** the PDF parser needed one fix to find its statements (section numbers in the
  outline titles). The definition of non-operating investments and the "Securities" label were
  written after its balance sheet had been read. The 2 % materiality threshold for R&D was set
  knowing Beiersdorf is at 3.7 %.

So Beiersdorf tests extraction and retrieval out of sample, but not the method choices.

## 5. What these numbers cannot show

- Four companies and 96 values are a small sample. 100 % here does not mean 100 % on the next
  report.
- Gold values were drafted with help of the parser and Claude, then checked by hand against the
  PDFs and by a test that finds every value on its cited page. An error in a metric definition
  would be in both gold and extraction.
- Offline mode runs inside a Claude Code session, which reports no per-call usage, so cost and
  latency per report are not measured.
