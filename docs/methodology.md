# Methodology

How eva-agent turns an annual report into ROIC and EVA. Every choice here is a judgment call;
the point of this document is to make each one explicit so it can be checked and challenged.

## 1. Definitions

| Measure | Formula |
|---|---|
| NOPAT | EBIT × (1 − tax rate) |
| Invested capital (IC) | Equity + financial debt + lease liabilities − excess cash |
| ROIC | NOPAT / average IC |
| EVA | NOPAT − WACC × average IC = (ROIC − WACC) × average IC |
| WACC | E/(D+E) × (r_f + β × MRP) + D/(D+E) × r_d × (1 − t) |

Implemented in `src/eva_agent/finance/`, with a hand-computed unit test for each formula.

## 2. Inputs: the 10 extracted metrics

All taken from the IFRS consolidated statements, for the current year and the prior year:

| Metric | Statement | Used for |
|---|---|---|
| Revenue | Income statement | Margins, scenarios |
| EBIT (operating profit) | Income statement | NOPAT |
| Profit before tax | Income statement | Effective tax rate |
| Income tax expense | Income statement | Effective tax rate |
| R&D expense | Income statement | Optional R&D adjustment |
| Total assets | Balance sheet | Validation (balance check, scale check) |
| Total equity | Balance sheet | IC |
| Financial debt | Notes | IC |
| Lease liabilities | Notes | IC |
| Cash and cash equivalents | Balance sheet | IC |

Exact line-item definitions are in `config/metrics.yaml`.

## 3. Choices and why

**Invested capital from the financing side.** IC can be built from the asset side
(operating assets minus non-interest-bearing liabilities) or from the financing side
(the capital investors provided). Both give the same number in theory. The financing view needs
four balance sheet lines instead of a dozen and is easier to verify against the report, so the
extraction error surface is smaller. The operating view is not built (see limitations).

**Goodwill stays in IC.** Equity already contains it. Leaving it in measures the return on the
price actually paid for acquisitions, which is what shareholders care about. Excluding it would
measure the return of the operating business only. For an acquisitive company like SAP the
difference is large; an ROIC without goodwill is a possible extension, not built.

**IFRS 16 leases are debt.** Lease liabilities are added to IC. This is consistent with EBIT under
IFRS 16, which contains depreciation of right-of-use assets but not the lease interest.

**No double counting of leases.** Balance sheets often show one line "financial liabilities"
that already contains lease liabilities and derivatives. SAP is an example: Note (D.5) reports
lease liabilities as a share of current and non-current financial liabilities. So financial debt
is taken from the notes, excluding leases, and lease liabilities are added separately.

**All cash is excess cash by default.** Cash and cash equivalents are deducted. Short-term
investments are not extracted and so stay in IC, which understates ROIC slightly (conservative).
An operating cash share can be set in the config.

**Average capital.** NOPAT is earned over the year, so it is compared to the average of opening
and closing IC. The report contains two balance sheets, so this works for the current year only.
For the prior year, ROIC is shown on closing capital and labelled as such.

**Tax rate.** Default: the effective rate of the year (income tax expense / profit before tax),
because it is taken directly from the report. One-off tax effects distort it (SAP 2024: 33.9 %,
2025: 28.7 %); the statutory rate from the tax reconciliation note would be the alternative,
not built. A pre-tax loss makes the
effective rate undefined; the code raises an error instead of guessing. A known limitation:
NOPAT should strictly use the tax on operating profit only (adding back the tax shield on
interest). This is left out for simplicity and documented here.

**IFRS, not non-IFRS.** Companies also publish adjusted ("non-IFRS") figures that exclude
share-based compensation, restructuring and acquisition effects. EVA here starts from audited IFRS
figures. Share-based compensation is a real cost and stays in. Large one-offs such as restructuring
are shown in the analysis but not removed automatically, because that removal is a judgment call.

## 4. Optional adjustment: R&D capitalization

Accounting expenses R&D; the EVA view treats it as an investment. With the adjustment switched on:

- the R&D of the last N years is capitalized and amortized straight-line, starting the year
  after the spending,
- NOPAT increases by (R&D expense − amortization) × (1 − t),
- IC increases by the remaining R&D asset.

This needs N + 1 years of R&D history, more than one report contains. The history comes from the
multi-year summary in the report if available; otherwise the adjustment stays off.
Useful life is an assumption in the config (default 3 years, as software R&D ages fast).

## 5. WACC

WACC is neither extracted nor estimated by the LLM. It is built in `finance/wacc.py` from
inputs in `config/assumptions.yaml`, each with a source:

| Input | Choice | Source |
|---|---|---|
| Risk-free rate | 2.85 %, 10-year Bund yield at 31 Dec 2025 | Federal Ministry of Finance, Monatsbericht Jan 2026 |
| Market risk premium | 6.0 %, midpoint of 5.25–6.75 % | IDW FAUB recommendation, Sept 2025 |
| Beta | Industry unlevered beta (corrected for cash), relevered | Damodaran, Europe, Jan 2026 |
| Capital structure | Industry D/E at market values | Damodaran, Europe, Jan 2026 |
| Cost of debt | Risk-free rate + rating spread | Rating from the report, spread from Damodaran, Jan 2026 |
| Tax rate | Effective tax rate of the year | Extracted metrics |

**Why industry beta and industry D/E.** A single company's regression beta is noisy, and book
values distort the capital structure: SAP's market value of equity is several times its book
equity. A peer-group (industry) beta and a target capital structure at market values are the
standard way around both. Relevering uses Hamada: β_L = β_U × (1 + (1 − t) × D/E).

**Why not the disclosed impairment rates.** IAS 36 requires the discount rates of the goodwill
impairment test, but all three companies disclose them per cash-generating unit (SAP and
Heidelberg Materials after tax, adidas only before tax), not as one group WACC. They are shown
as a plausibility check in every memo, not used as input:

| Company | Impairment test rates 2025 | WACC used here 2025 |
|---|---|---|
| SAP | 10.2 % to 11.7 % after tax (page 259) | 8.5 % |
| adidas | 11.7 % to 16.4 % before tax (page 343) | 9.1 % |
| Heidelberg Materials | 8.0 % to 8.9 % after tax for the CGUs with most goodwill (page 248) | 8.3 % |

Heidelberg Materials fits. For adidas only pre-tax rates are disclosed, which are higher by
construction. SAP's rates are about 2 to 3 points higher than the WACC built here. Likely reasons:
SAP tests at segment level with fair value less costs of disposal, where market participants'
rates for a single business are used, and impairment tests are deliberately conservative.
This gap is a real sensitivity: at 11 % WACC SAP's 2025 EVA would be about 1,140 lower (EUR 456 million per
percentage point, see the memo), still positive.

The calculation refuses to run while an input has no source.

## 6. Valuation date

The fiscal year 2025 report is evaluated as of 31 December 2025. Market inputs (risk-free rate,
beta) are taken as of that date, not as of today, so the analysis is consistent with the report.

## 7. Known limitations

- Only reported numbers; no analyst adjustments beyond those listed here.
- Tax shield on interest not removed from operating taxes (see section 3).
- One WACC for the whole group; no segment-level cost of capital.
- WACC uses the 10-year Bund yield instead of the full Svensson yield curve.
- Short-term investments are not deducted from IC.
- Not built: the operating-side IC as a cross-check, ROIC without goodwill, the statutory tax
  rate as an alternative.
- The R&D adjustment (section 4) is implemented and tested but off for all three companies: with
  a 3-year life it needs 4 years of R&D expense, and each analysis uses one report with 2 years.
- Gold values are verified by hand and by a test against the PDF pages, but they still rest on
  this project's metric definitions; another analyst could define financial debt differently.
- Page selection and search were tuned on the same three reports that are evaluated, so the
  retrieval coverage reported in the README is an in-sample number.
