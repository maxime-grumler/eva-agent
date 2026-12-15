# Gold values

Reference values for the evaluation: 12 metrics × 2 fiscal years × 4 companies = 96 values
(one CSV per company), plus `history.csv` with prior-year values from earlier reports.

| Column | Meaning |
|---|---|
| `value` | The metric as defined in `config/metrics.yaml` (EUR millions, expenses positive) |
| `page` | Page in the report PDF (equals the printed page number in all reports) |
| `components` | The printed numbers that add up to the value, for example current + non-current; `number@page` when the parts are on different pages |
| `source_text` | The line or sentence in the report the value comes from |
| `status` | `verified`: checked by hand against the PDF, and by `tests/test_gold.py`; `absent`: the report has no such line (value empty) |
| `report_file` | `history.csv` only: the report the value is read from |

How the values were made: statement metrics come from the deterministic statement parser
(`src/eva_agent/ingest/pdf.py`, no LLM involved); note metrics were read from the pages listed.
They are independent of the LLM extraction they are used to evaluate.

Traps that the values deliberately include:

- adidas uses the label "Income taxes" both for tax expense (income statement, page 311) and for
  current tax liabilities (balance sheet, page 310).
- SAP's balance sheet line "Financial liabilities" contains lease liabilities; financial debt
  comes from Note (E.3) on page 272.
- adidas does not show R&D in the income statement; it is stated in a note sentence (page 385).
- Heidelberg Materials reports R&D spending (156.8) and R&D expense (119.8); only the expense counts.
- Beiersdorf's securities (current and non-current, EUR 3.1 billion) are non-operating
  investments; they halve reported ROIC if left in capital.
- adidas and Beiersdorf show no one-off line above EBIT, so `one_off_result` is `absent`: the
  right answer is "not found".
- SAP's 2021 R&D (history) comes from the 2022 report and still includes Qualtrics.
