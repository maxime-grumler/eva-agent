# Plain RAG vs agent

32 questions, offline, answered by claude-opus-5-5, agent inputs: LLM extraction, validated values only. Run 2026-12-15 14:27 UTC.

| | calculation | comparison | goal_seek | held_out | lookup | multi_step | notes_lookup | scenario | valuation | All | Tool calls per question | Cost per question (USD) | Seconds per question |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rag | 4/8 | 0/2 | 1/2 | 2/4 | 4/4 | 2/2 | 2/4 | 1/3 | 1/3 | 17/32 | 0.0 | n/a | n/a |
| agent | 7/8 | 2/2 | 2/2 | 4/4 | 4/4 | 2/2 | 4/4 | 3/3 | 3/3 | 31/32 | 1.1 | n/a | n/a |

Wrong answers:

- rag sap-roic: got None, expected 13.52
- rag sap-eva: got None, expected 2,629.47
- rag sap-scenario-wacc: got None, expected -525.00
- rag adidas-rd: got None, expected 154.00
- agent adidas-ic: got 9943.0, expected 10,062.00
- rag adidas-eva-2024: got 186.2, expected 178.78
- rag hm-rd: got None, expected 119.80
- rag hm-scenario-capital: got 210.7, expected 208.11
- rag cmp-roic: got 19.4, expected 19.65
- rag cmp-eva: got 405.9, expected 432.25
- rag sap-breakeven: got None, expected 17.01
- rag sap-momentum: got None, expected 3.92
- rag hm-growth-share: got 34.1, expected 33.66
- rag sap-eva-reported-2024: got None, expected -768.77
- rag bdf-roic: got 19.4, expected 19.65
- rag bdf-lease: got None, expected 235.00
