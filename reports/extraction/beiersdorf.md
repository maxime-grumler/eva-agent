# Beiersdorf AG: value creation 2025

*Source of inputs: LLM extraction, validated values only. EUR millions. Method: [methodology](../../docs/methodology.md).*

**Beiersdorf AG creates value in 2025:** ROIC of 19.7 % against a WACC of 6.9 %, a spread of +12.8 pp and an EVA of +627 after adjustments (reported: +412). EVA Momentum (change in EVA / prior-year revenue) is -0.1 %.

*Note: No separate one-off line above EBIT was found; counted as 0.*

## ROIC vs WACC

| | 2025 | 2024 |
|---|---:|---:|
| Revenue | 9,852 | 9,850 |
| EBIT margin | 13.4 % | 13.1 % |
| Effective tax rate | 29.2 % | 30.0 % |
| ROIC reported | 12.3 % | 11.9 % |
| NOPAT adjusted | 966 | 948 |
| Adjusted capital (year end) | 5,238 | 4,592 |
| Capital base for ROIC | 4,915 (average) | 4,458 (average) |
| **ROIC adjusted** | **19.7 %** | **21.3 %** |
| WACC | 6.9 % | 6.9 % |
| EVA reported | +412 | +383 |
| **EVA adjusted** | **+627** | **+641** |

## EVA in one line (2025)

| Step | Value |
|---|---:|
| Adjusted EBIT | 1,363 |
| − Taxes at 29.2 % | -397 |
| = NOPAT | 966 |
| − Capital charge (6.9 % × 4,915) | -339 |
| **= EVA** | **+627** |

## From reported to adjusted EVA (2025)

| Step | NOPAT | Capital | EVA |
|---|---:|---:|---:|
| Reported (EBIT after tax; equity + debt + leases − cash) | 935 | 7,594 | +412 |
| Non-operating investments out of capital | 0 | -3,365 | +232 |
| One-off result normalized | 0 | 0 | 0 |
| R&D capitalized | +31 | +686 | -17 |
| **Adjusted** | **966** | **4,915** | **+627** |

R&D is 3.7 % of revenue, so it is capitalized and amortized straight-line over 3 years. One-off result in 2025: 0. See the methodology for each adjustment.

## What moves EVA (2025 base)

| Scenario | EVA change |
|---|---:|
| EBIT margin +1 pp | +70 |
| Revenue +10 %, capital unchanged | +97 |
| Revenue +10 %, capital +10 % | +63 |
| Invested capital -10 % | +34 |
| WACC +1 pp | -49 |

## WACC build-up

| Input | Value | Source |
|---|---:|---|
| Risk-free rate | 2.9 % | Yield of 10-year German government bonds at 31 Dec 2025 (2.85 %), Federal Ministry of Finance, Monatsbericht January 2026, chapter 3.4 "Kreditaufnahme des Bundes". |
| Market risk premium | 6.0 % | IDW FAUB recommendation of September 2025: 5.25 % to 6.75 % before personal taxes (KPMG, "Aktualisierte Kapitalkostenempfehlungen des FAUB", September 2025). Midpoint used. |
| Unlevered beta | 0.71 | Damodaran, Betas by Sector, Europe, updated 5 Jan 2026, industry "Household Products", unlevered beta corrected for cash (65 firms). |
| Relevered beta (2025) | 0.78 | Hamada, industry D/E 0.14 |
| Cost of equity | 7.6 % | CAPM |
| Cost of debt after tax | 2.3 % | Credit spread 0.4 %: No agency rating found in the report. Synthetic rating from interest coverage (Damodaran method): EBIT 1,320 / interest expense 24 = 55x, which maps to Aaa/AAA, spread 0.40 % (Damodaran, Ratings, Interest Coverage Ratios and Default Spread, Jan 2026). |

**Cross-check.** Beiersdorf AG's own goodwill impairment test used discount rates of 8.7 % to 9.6 % before tax (page 260). Pre-tax rates are higher than an after-tax WACC by construction, so only the order of magnitude can be compared.

## What the market pays for

| | 2025 | 2024 |
|---|---:|---:|
| Enterprise value (market cap + minorities + debt + leases − cash − investments) | 16,400 | 23,132 |
| − Adjusted capital (year end) | 5,238 | 4,592 |
| = Market value added (MVA) | +11,162 | +18,540 |
| Value of current operations (capital + EVA / WACC) | 14,337 | 13,910 |
| **Future growth value** (enterprise value − current operations) | **+2,063** | **+9,222** |
| Share of enterprise value that needs EVA growth | 12.6 % | 39.9 % |

A high future growth value means the share price already assumes EVA will rise; a negative one means the market values the business below what today's EVA would justify.

## Inputs and where they come from

| Metric | 2025 | 2024 | Page | Quote (2025) |
|---|---:|---:|---:|---|
| Revenue | 9,852.0 | 9,850.0 | 233 | Sales 01 9,850 9,852 |
| EBIT (operating profit) | 1,320.0 | 1,294.0 | 233 | Operating result (EBIT) 1,294 1,320 |
| Profit before tax | 1,348.0 | 1,326.0 | 233 | Profit before tax 1,326 1,348 |
| Income tax expense | 393.0 | 398.0 | 178 | Income taxes totaled €393 million (previous year: €398 million). |
| R&D expense | 365.0 | 354.0 | 233 | Research and development expenses 04 -354 -365 |
| Total assets | 12,758.0 | 13,011.0 | 235 | 13,011 12,758 |
| Total equity | 8,618.0 | 8,495.0 | 235 | Equity 8,495 8,618 |
| Financial debt | 23.0 | 30.0 | 277 | Other financial liabilities primarily comprise short-term bank loans amounting to €23 mill |
| Lease liabilities | 194.0 | 235.0 | 288 | Lease liabilities 235 -77 -9 — 45 194 |
| Cash and cash equivalents | 1,200.0 | 1,207.0 | 235 | Cash and cash equivalents 17 1,207 1,200 |
| Non-operating investments | 3,105.0 | 3,625.0 | 235 | Non-current securities 16 2,466 1,845 / Current securities 16 1,159 1,260 |
| One-off result above EBIT | 0 | 0 | – | no such line found, counted as 0 |

Every number above is either quoted from the report (page given) or calculated in `src/eva_agent/finance` from those quotes and the sourced assumptions. Opening balances for the prior year and R&D history come from earlier reports (`data/gold/history.csv`).
