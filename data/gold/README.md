# Gold values

Reference values for the evaluation: 10 metrics × 2 fiscal years × 3 companies = 60 values.

| Column | Meaning |
|---|---|
| `value` | The metric as defined in `config/metrics.yaml` (EUR millions, expenses positive) |
| `page` | Page in the report PDF (equals the printed page number in all three reports) |
| `components` | The printed numbers that add up to the value, for example current + non-current |
| `source_text` | The line or sentence in the report the value comes from |
| `status` | `draft` = prepared from the report pages; `verified` = checked by hand against the PDF |

How the drafts were made: statement metrics come from the deterministic statement parser
(`src/eva_agent/ingest/pdf.py`, no LLM involved); note metrics were read from the pages listed.
They are independent of the LLM extraction they are used to evaluate.

Traps that the values deliberately include:

- adidas uses the label "Income taxes" both for tax expense (income statement, page 311) and for
  current tax liabilities (balance sheet, page 310).
- SAP's balance sheet line "Financial liabilities" contains lease liabilities; financial debt
  comes from Note (E.3) on page 272.
- adidas does not show R&D in the income statement; it is stated in a note sentence (page 385).
- Heidelberg Materials reports R&D spending (156.8) and R&D expense (119.8); only the expense counts.
