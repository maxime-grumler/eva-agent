# Heidelberg Materials AG: value creation 2025

*Source of inputs: LLM extraction, validated values only. EUR millions. Method: [methodology](../../docs/methodology.md).*

**Heidelberg Materials AG creates value in 2025:** ROIC of 9.3 % against a WACC of 8.3 %, a spread of +1.0 pp and an EVA of +261.

## ROIC vs WACC

| | 2025 | 2024 |
|---|---:|---:|
| Revenue | 21,460 | 21,156 |
| EBIT margin | 14.5 % | 13.1 % |
| Effective tax rate | 25.7 % | 27.2 % |
| NOPAT | 2,317 | 2,014 |
| Invested capital (year end) | 24,785 | 24,951 |
| Capital base for ROIC | 24,868 (average) | 24,951 (closing) |
| ROIC | 9.3 % | 8.1 % |
| WACC | 8.3 % | 8.2 % |
| **EVA** | **+261** | **-43** |

## EVA bridge 2025

| Step | Value |
|---|---:|
| EBIT | 3,118 |
| − Taxes at 25.7 % | -800 |
| = NOPAT | 2,317 |
| − Capital charge (8.3 % × 24,868) | -2,056 |
| **= EVA** | **+261** |

## What moves EVA (2025 base)

| Scenario | EVA change |
|---|---:|
| EBIT margin +1 pp | +160 |
| Revenue +10 % at constant margin | +232 |
| Invested capital -10 % | +206 |
| WACC +1 pp | -249 |

## WACC build-up

| Input | Value | Source |
|---|---:|---|
| Risk-free rate | 2.9 % | Yield of 10-year German government bonds at 31 Dec 2025 (2.85 %), Federal Ministry of Finance, Monatsbericht January 2026, chapter 3.4 "Kreditaufnahme des Bundes". |
| Market risk premium | 6.0 % | IDW FAUB recommendation of September 2025: 5.25 % to 6.75 % before personal taxes (KPMG, "Aktualisierte Kapitalkostenempfehlungen des FAUB", September 2025). Midpoint used. |
| Unlevered beta | 0.94 | Damodaran, Betas by Sector, Europe, updated 5 Jan 2026, industry "Building Materials", unlevered beta corrected for cash (84 firms). |
| Relevered beta (2025) | 1.06 | Hamada, industry D/E 0.18 |
| Cost of equity | 9.2 % | CAPM |
| Cost of debt after tax | 2.9 % | Credit spread 1.1 %: Rating BBB (S&P) / Baa2 (Moody's), Heidelberg Materials Annual and Sustainability Report 2025, page 269. Spread for Baa2/BBB from Damodaran, Ratings and Default Spread, Jan 2026. |

**Cross-check.** Heidelberg Materials AG's own goodwill impairment test used discount rates of 8.0 % to 8.9 % after tax (page 248). The WACC used here lies inside that range.

## Inputs and where they come from

| Metric | 2025 | 2024 | Page | Quote (2025) |
|---|---:|---:|---:|---|
| Revenue | 21,460.2 | 21,156.4 | 214 | Revenue 7.1 21,156.4 21,460.2 |
| EBIT (operating profit) | 3,117.5 | 2,767.9 | 214 | Earnings before interest and taxes (EBIT) 2,767.9 3,117.5 |
| Profit before tax | 2,924.4 | 2,586.5 | 214 | Profit before tax from continuing operations 2,586.5 2,924.4 |
| Income tax expense | 750.7 | 704.3 | 214 | Income taxes 7.10 –704.3 –750.7 |
| R&D expense | 119.8 | 129.5 | 248 | Spending on research and development of €119.8 million (previous year: 129.5) was recorded |
| Total assets | 36,139.0 | 37,301.7 | 216 | Balance sheet total 37,301.7 36,139.0 |
| Total equity | 19,300.9 | 19,974.8 | 216 | Total equity 19,974.8 19,300.9 |
| Financial debt | 6,919.1 | 7,052.3 | 216 | Bonds payable 9.14 5,598.9 5,354.8 / Bonds payable (current portion) 9.14 1,078.7 1,075.8  |
| Lease liabilities | 1,192.8 | 1,143.6 | 262 | Lease liabilities
916.0
227.6
963.2
229.6 / Lease liabilities
916.0
227.6
963.2
229.6 |
| Cash and cash equivalents | 2,627.4 | 3,220.1 | 216 | Cash and cash equivalents 8.13 3,220.1 2,627.4 |

Every number above is either quoted from the report (page given) or calculated in `src/eva_agent/finance` from those quotes and the sourced assumptions.
