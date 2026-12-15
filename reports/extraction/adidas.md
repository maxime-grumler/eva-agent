# adidas AG: value creation 2025

*Source of inputs: LLM extraction, validated values only. EUR millions. Method: [methodology](../../docs/methodology.md).*

**adidas AG creates value in 2025:** ROIC of 16.3 % against a WACC of 9.1 %, a spread of +7.2 pp and an EVA of +684.

## ROIC vs WACC

| | 2025 | 2024 |
|---|---:|---:|
| Revenue | 24,811 | 23,683 |
| EBIT margin | 8.3 % | 5.6 % |
| Effective tax rate | 24.3 % | 26.5 % |
| NOPAT | 1,556 | 983 |
| Invested capital (year end) | 10,062 | 8,999 |
| Capital base for ROIC | 9,530 (average) | 8,999 (closing) |
| ROIC | 16.3 % | 10.9 % |
| WACC | 9.1 % | 9.1 % |
| **EVA** | **+684** | **+164** |

## EVA bridge 2025

| Step | Value |
|---|---:|
| EBIT | 2,056 |
| − Taxes at 24.3 % | -500 |
| = NOPAT | 1,556 |
| − Capital charge (9.1 % × 9,530) | -871 |
| **= EVA** | **+684** |

## What moves EVA (2025 base)

| Scenario | EVA change |
|---|---:|
| EBIT margin +1 pp | +188 |
| Revenue +10 % at constant margin | +156 |
| Invested capital -10 % | +87 |
| WACC +1 pp | -95 |

## WACC build-up

| Input | Value | Source |
|---|---:|---|
| Risk-free rate | 2.9 % | Yield of 10-year German government bonds at 31 Dec 2025 (2.85 %), Federal Ministry of Finance, Monatsbericht January 2026, chapter 3.4 "Kreditaufnahme des Bundes". |
| Market risk premium | 6.0 % | IDW FAUB recommendation of September 2025: 5.25 % to 6.75 % before personal taxes (KPMG, "Aktualisierte Kapitalkostenempfehlungen des FAUB", September 2025). Midpoint used. |
| Unlevered beta | 1.10 | Damodaran, Betas by Sector, Europe, updated 5 Jan 2026, industry "Shoe", unlevered beta corrected for cash (9 firms). The broader "Apparel" industry has 0.7751. |
| Relevered beta (2025) | 1.29 | Hamada, industry D/E 0.23 |
| Cost of equity | 10.6 % | CAPM |
| Cost of debt after tax | 2.7 % | Credit spread 0.8 %: Rating A (S&P, upgraded June 2025) / A3 (Moody's), adidas Annual Report 2025, pages 93 and 360. Spread for A2/A from Damodaran, Ratings and Default Spread, Jan 2026. |

**Cross-check.** adidas AG's own goodwill impairment test used discount rates of 11.7 % to 16.4 % before tax (page 343). Pre-tax rates are higher than an after-tax WACC by construction, so only the order of magnitude can be compared.

## Inputs and where they come from

| Metric | 2025 | 2024 | Page | Quote (2025) |
|---|---:|---:|---:|---|
| Revenue | 24,811.0 | 23,683.0 | 311 | Net sales 36 24,811 23,683 4.8% |
| EBIT (operating profit) | 2,056.0 | 1,337.0 | 311 | Operating profit 2,056 1,337 53.8% |
| Profit before tax | 1,820.0 | 1,121.0 | 311 | Income before taxes 1,820 1,121 62.3% |
| Income tax expense | 443.0 | 297.0 | 311 | Income taxes 34 443 297 49.0% |
| R&D expense | 154.0 | 170.0 | 385 | as well as expenses for research and development, which amounted to € 154 million in 2025  |
| Total assets | 20,262.0 | 20,655.0 | 309 | Total assets 20,262 20,655 (1.9%) |
| Total equity | 6,125.0 | 5,867.0 | 310 | Total equity 6,125 5,867 4.4% |
| Financial debt | 2,641.0 | 2,485.0 | 310 | Short-term borrowings 16 645 570 13.3% / Long-term borrowings 16 1,996 1,915 4.3% |
| Lease liabilities | 2,913.0 | 3,102.0 | 310 | Current lease liabilities 19 603 607 (0.7%) / Non-current lease liabilities 19 2,310 2,495 |
| Cash and cash equivalents | 1,617.0 | 2,455.0 | 309 | Cash and cash equivalents 04 1,617 2,455 (34.1%) |

Every number above is either quoted from the report (page given) or calculated in `src/eva_agent/finance` from those quotes and the sourced assumptions.
