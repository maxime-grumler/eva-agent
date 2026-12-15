# SAP SE: value creation 2025

*Source of inputs: LLM extraction, validated values only. EUR millions. Method: [methodology](../../docs/methodology.md).*

**SAP SE creates value in 2025:** ROIC of 15.0 % against a WACC of 8.5 %, a spread of +6.5 pp and an EVA of +2,982.

## ROIC vs WACC

| | 2025 | 2024 |
|---|---:|---:|
| Revenue | 36,800 | 34,176 |
| EBIT margin | 26.1 % | 13.6 % |
| Effective tax rate | 28.7 % | 33.9 % |
| NOPAT | 6,860 | 3,085 |
| Invested capital (year end) | 44,329 | 46,849 |
| Capital base for ROIC | 45,589 (average) | 46,849 (closing) |
| ROIC | 15.0 % | 6.6 % |
| WACC | 8.5 % | 8.5 % |
| **EVA** | **+2,982** | **-886** |

## EVA bridge 2025

| Step | Value |
|---|---:|
| EBIT | 9,617 |
| − Taxes at 28.7 % | -2,757 |
| = NOPAT | 6,860 |
| − Capital charge (8.5 % × 45,589) | -3,878 |
| **= EVA** | **+2,982** |

## What moves EVA (2025 base)

| Scenario | EVA change |
|---|---:|
| EBIT margin +1 pp | +263 |
| Revenue +10 % at constant margin | +686 |
| Invested capital -10 % | +388 |
| WACC +1 pp | -456 |

## WACC build-up

| Input | Value | Source |
|---|---:|---|
| Risk-free rate | 2.9 % | Yield of 10-year German government bonds at 31 Dec 2025 (2.85 %), Federal Ministry of Finance, Monatsbericht January 2026, chapter 3.4 "Kreditaufnahme des Bundes". |
| Market risk premium | 6.0 % | IDW FAUB recommendation of September 2025: 5.25 % to 6.75 % before personal taxes (KPMG, "Aktualisierte Kapitalkostenempfehlungen des FAUB", September 2025). Midpoint used. |
| Unlevered beta | 0.96 | Damodaran, Betas by Sector, Europe, updated 5 Jan 2026, industry "Software (System & Application)", unlevered beta corrected for cash (290 firms). |
| Relevered beta (2025) | 1.01 | Hamada, industry D/E 0.07 |
| Cost of equity | 8.9 % | CAPM |
| Cost of debt after tax | 2.5 % | Credit spread 0.7 %: Rating A+ (S&P) / A1 (Moody's), SAP Integrated Report 2025, page 66. Spread for A1/A+ from Damodaran, Ratings, Interest Coverage Ratios and Default Spread, Jan 2026. |

**Cross-check.** SAP SE's own goodwill impairment test used discount rates of 10.2 % to 11.7 % after tax (page 259). The WACC used here is below that range; see the methodology for why the two differ.

## Inputs and where they come from

| Metric | 2025 | 2024 | Page | Quote (2025) |
|---|---:|---:|---:|---|
| Revenue | 36,800.0 | 34,176.0 | 211 | Total revenue (A.1), (C.2) 36,800 34,176 31,207 |
| EBIT (operating profit) | 9,617.0 | 4,665.0 | 211 | Operating profit 9,617 4,665 5,799 |
| Profit before tax | 10,270.0 | 4,764.0 | 211 | Profit before tax from continuing operations (C.2) 10,270 4,764 5,341 |
| Income tax expense | 2,944.0 | 1,614.0 | 247 | Total income tax expense 2,944 1,614 1,741 |
| R&D expense | 6,633.0 | 6,514.0 | 211 | Research and development (D.9) –6,633 –6,514 –6,324 |
| Total assets | 70,362.0 | 74,237.0 | 213 | Total assets 70,362 74,237 |
| Total equity | 45,073.0 | 45,806.0 | 213 | Total equity (E.2) 45,073 45,806 |
| Financial debt | 5,792.0 | 8,937.0 | 272 | Financial debt 1,600 4,550 1,598 4,194 5,792 3,639 5,746 3,636 5,301 8,937 / Financial deb |
| Lease liabilities | 1,684.0 | 1,715.0 | 263 | Current lease liabilities 254 295 / Non-current lease liabilities 1,430 1,420 |
| Cash and cash equivalents | 8,220.0 | 9,609.0 | 213 | Cash and cash equivalents (E.3) 8,220 9,609 |

Every number above is either quoted from the report (page given) or calculated in `src/eva_agent/finance` from those quotes and the sourced assumptions.
