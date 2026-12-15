# Fault injection: which extraction errors does validation catch?

Run 2026-12-15 14:04 UTC. Each row breaks one gold value in one way and
runs the unchanged validation; *caught* means the value is rejected. No LLM involved.

| Fault | sap | adidas | heidelberg_materials | beiersdorf | All |
|---|---:|---:|---:|---:|---:|
| other_year | 18/24 | 18/22 | 18/24 | 16/22 | 70/92 (76%) |
| thousands | 24/24 | 22/22 | 24/24 | 22/22 | 92/92 (100%) |
| wrong_unit | 24/24 | 22/22 | 24/24 | 22/22 | 92/92 (100%) |
| wrong_page | 22/24 | 22/22 | 22/24 | 22/22 | 88/92 (96%) |
| invented_quote | 24/24 | 22/22 | 24/24 | 22/22 | 92/92 (100%) |
| wrong_line | 0/18 | 0/14 | 0/18 | 0/16 | 0/66 (0%) |
| missing_part | 0/6 | 0/6 | 0/2 | 0/2 | 0/16 (0%) |
| **All** | 112/144 | 106/130 | 112/140 | 104/128 | **434/542 (80%)** |
