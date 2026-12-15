# Evaluation

All numbers measured with Claude Opus 5.5 on 15 Dec 2026. Raw results: [`data/results`](../data/results).

## 1. Reading numbers from the reports

12 numbers × 2 years × 4 companies = 96 values, compared with hand-checked reference values
([`data/gold`](../data/gold)).

**Result: 96 / 96 correct, 0 false alarms.** ROIC and EVA from the extracted numbers are
identical to those from the reference values.

## 2. What the checks would catch

Because no mistakes occurred, mistakes were injected on purpose (`uv run eva eval-faults`):

| Mistake | Caught |
|---|---:|
| Thousands instead of millions, wrong unit, invented quote | 100 % |
| Wrong page | 96 % |
| Prior-year column | 76 % |
| Number from the neighbouring line | 0 % |
| Sum with a part missing | 0 % |
| **All 542 cases** | **80 %** |

The checks catch format errors and made-up evidence. They cannot catch a number that is really
printed on the cited page, but on the wrong line.

## 3. Answering questions

32 questions, answer computed from the reference values. Two setups:
**agent** (calls calculation tools) and **plain RAG** (the model alone, given the full financial
statements and the method).

| | First 20 questions | 12 harder questions | All |
|---|---:|---:|---:|
| Agent | 19 / 20 | 12 / 12 | **31 / 32** |
| Plain RAG | 13 / 20 | 4 / 12 | **17 / 32** |

- The model alone handles simple lookups, but fails when numbers from the notes are needed or
  several steps come together.
- The agent's one miss: no tool returns capital before adjustments.
- In an earlier version, RAG saw only search hits and got 5 / 20 ([`v1`](../data/results/v1)).

## 4. Caveats

- **Small sample:** four companies, two years.
- **Beiersdorf was added later** as a test company. Extraction was not tuned on it, but the PDF
  parser needed one fix and two method choices were made after reading its report.
- **Tools were added after the first round**, knowing which questions failed. The 12 new
  questions are the blind part.
- **Reference values** were drafted with the parser and Claude, then checked against the PDFs.
- **Cost and speed** are not measured: the run used offline mode, where Claude Code subagents
  answered exported requests without seeing the reference values.
