# Plain RAG vs agent

20 questions, offline, answered by claude-opus-5-5 (Claude Code subagent, offline mode), agent inputs: LLM extraction, validated values only. Run 2026-12-15 11:13 UTC.

| | calculation | lookup | multi_step | notes_lookup | scenario | All | Tool calls per question | Cost per question (USD) | Seconds per question |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rag | 0/7 | 4/4 | 0/2 | 1/4 | 0/3 | 5/20 | 0.0 | n/a | n/a |
| agent | 7/7 | 4/4 | 0/2 | 4/4 | 3/3 | 18/20 | 1.1 | n/a | n/a |

Wrong answers:

- rag sap-debt: got 9385, expected 8,937.00
- rag sap-ebit-change: got 5370, expected 4,952.00
- agent sap-ebit-change: got None, expected 4,952.00
- rag sap-roic: got None, expected 15.05
- rag sap-eva: got None, expected 2,981.98
- rag sap-scenario-wacc: got None, expected -455.89
- rag adidas-rd: got None, expected 154.00
- rag adidas-ic: got None, expected 10,062.00
- rag adidas-eva-2024: got None, expected 163.91
- rag adidas-scenario-margin: got None, expected 187.72
- rag hm-revenue-change: got None, expected 303.80
- agent hm-revenue-change: got None, expected 303.80
- rag hm-rd: got None, expected 119.80
- rag hm-wacc: got None, expected 8.27
- rag hm-roic-2024: got None, expected 8.07
- rag hm-scenario-capital: got None, expected 205.64
- rag hm-nopat: got None, expected 2,317.23
