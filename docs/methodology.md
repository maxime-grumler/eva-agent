# Methodology

How eva-agent turns an annual report into ROIC and EVA. Every choice here is a judgment call;
the point of this document is to make each one explicit so it can be checked and challenged.

## 1. Definitions

| Measure | Formula |
|---|---|
| NOPAT | EBIT × (1 − tax rate) |
| Invested capital (C) | Equity + financial debt + lease liabilities − excess cash − non-operating investments |
| ROIC | NOPAT / average C |
| EVA | NOPAT − WACC × average C = (ROIC − WACC) × average C |
| WACC | E/(D+E) × (r_f + β × MRP) + D/(D+E) × r_d × (1 − t) |
| EVA Momentum | (EVA this year − EVA last year) / revenue last year |
| Enterprise value (EV) | Market cap + non-controlling interests + financial debt + leases − cash − non-operating investments |
| MVA | EV − invested capital at year end |
| Current operations value (COV) | Invested capital + EVA / WACC (today's EVA forever, no growth) |
| Future growth value (FGV) | EV − COV: the part of the price that needs EVA to grow |
| Break-even EBIT margin | WACC × C / (1 − t) / revenue: the margin at which EVA is zero |

Every figure exists twice: **reported** (IFRS figures as printed, only the capital definition
applied) and **adjusted** (after the three adjustments in section 4). Unless a question or table
says "reported", ROIC, NOPAT and EVA mean the adjusted figures. Each memo shows a bridge from one
to the other, so every adjustment can be seen and questioned on its own.

Implemented in `src/eva_agent/finance/` and `src/eva_agent/analysis.py`, with a hand-computed
unit test for each formula.

## 2. Inputs

**12 metrics per year, extracted from the report** (definitions in `config/metrics.yaml`):

| Metric | Where | Used for |
|---|---|---|
| Revenue | Income statement | Margins, momentum, scenarios |
| EBIT (operating profit) | Income statement | NOPAT |
| Profit before tax, income tax expense | Income statement | Effective tax rate |
| R&D expense | Income statement or notes | R&D adjustment |
| One-off result | Income statement, own line above EBIT | One-off adjustment |
| Total assets | Balance sheet | Validation only |
| Total equity, cash | Balance sheet | Capital |
| Financial debt, lease liabilities | Notes | Capital |
| Non-operating investments | Balance sheet or notes | Capital |

**Prior-year history** (`data/gold/history.csv`, hand-read, every value checked by a test
against its page): the 2023 balance sheet lines, so that 2024 can also use average capital, and
the R&D expense of 2021 to 2023 for the R&D asset. They come from earlier reports of each
company. Where a later report restated a number, the latest printed version is used.

**Market values** (`config/assumptions.yaml`): market capitalization at year end and the
book value of non-controlling interests, each with its page.

## 3. Choices and why

**Invested capital from the financing side.** Capital can be built from the asset side
(operating assets minus non-interest-bearing liabilities) or from the financing side
(the capital investors provided). Both give the same number in theory. The financing view needs
a few balance sheet lines instead of a dozen and is easier to verify against the report.

**Consistency between NOPAT and capital.** NOPAT is EBIT, so it contains no interest, dividends
or results from financial investments. Capital must then exclude the assets that produce those
results. That is why cash and non-operating investments (equity investments, securities, time
deposits whose income is reported below EBIT) are deducted. Without this, Beiersdorf with its
EUR 3.1 billion of securities looks like a 12 % ROIC business instead of a 20 % one.
Derivatives, loans, receivables and plan assets are not deducted: they are either operating or
too small to matter.

**Goodwill stays in capital.** Equity already contains it. Leaving it in measures the return on
the price actually paid for acquisitions, which is what shareholders care about.

**IFRS 16 leases are debt.** Lease liabilities are added to capital. This is consistent with EBIT
under IFRS 16, which contains the depreciation of right-of-use assets but not the lease interest.

**No double counting of leases.** Balance sheets often show one line "financial liabilities"
that already contains lease liabilities (SAP, Note D.5). Financial debt is taken from the notes
excluding leases, and leases are added separately.

**Average capital in both years.** NOPAT is earned over the year, so it is compared to the
average of opening and closing capital. The 2023 closing balance comes from the history file.

**Tax rate.** The effective rate of the year (income tax / profit before tax), taken directly
from the report. One-off tax effects distort it (SAP 2024: 33.9 %); the statutory rate would be
the alternative, not built. NOPAT should strictly use the tax on operating profit only; this is
left out and listed under limitations.

**IFRS, not non-IFRS.** EVA starts from audited IFRS figures, not from the company's own adjusted
("non-IFRS") figures. Share-based compensation is a real cost and stays in.

## 4. Adjustments from reported to adjusted EVA

Stern Stewart's EVA uses many possible adjustments. This project uses the three that change the
picture for these four companies and can be traced to a printed line. Each is a separate,
tested step.

**(a) Non-operating investments out of capital.** See section 3. Changes capital only.

**(b) One-off result normalized.** Only a result that the company itself shows as a separate
line above EBIT counts (SAP: "Restructuring"; Heidelberg Materials: "Additional ordinary result",
which also contains its goodwill impairments). The line is added back to EBIT after tax, so
NOPAT shows the recurring business. The after-tax charges since the first analyzed year stay in
capital: money spent on a restructuring is gone, and management should still earn a return on it.
No one-off is invented where the company shows none (adidas, Beiersdorf).

**(c) R&D capitalized.** Accounting expenses R&D; the EVA view treats it as an investment. The
R&D of the last three years is capitalized and written off straight-line over three years.
NOPAT rises by (R&D − amortization) × (1 − t); capital rises by the remaining R&D asset.
**Materiality:** only when R&D is at least 2 % of revenue. This applies to SAP (18 %) and
Beiersdorf (3.7 %), not to adidas or Heidelberg Materials (0.6 % each), where the adjustment
would add work and noise but not change the result.

What it does to 2025 EVA (EUR millions):

| Company | Reported EVA | (a) non-operating | (b) one-off | (c) R&D | Adjusted EVA |
|---|---:|---:|---:|---:|---:|
| SAP | 2,982 | +688 | −175 | −866 | 2,629 |
| adidas | 684 | +14 | 0 | 0 | 698 |
| Heidelberg Materials | 261 | +10 | +162 | 0 | 432 |
| Beiersdorf | 412 | +232 | 0 | −17 | 627 |

The R&D step lowers SAP's EVA: capitalizing adds EUR 12.9 billion of capital, and the capital
charge on it is larger than the NOPAT gain. In 2024 the one-off step moves SAP from −769 reported
to +1,291 adjusted: the EUR 3.1 billion restructuring of 2024 was a one-time charge, not a sign of
a business that destroys value.

**Goodwill impairments** are not added back as their own step. Heidelberg Materials' impairments
sit inside its one-off line and are normalized there. SAP had none (page 258). Beiersdorf's 2024
impairment on Chantecaille is inside other operating expenses, not on its own line, and stays
in: see limitations.

## 5. WACC

WACC is neither extracted nor estimated by the LLM. It is built in `finance/wacc.py` from inputs
in `config/assumptions.yaml`, each with a source:

| Input | Choice | Source |
|---|---|---|
| Risk-free rate | 2.85 %, 10-year Bund yield at 31 Dec 2025 | Federal Ministry of Finance, Monatsbericht Jan 2026 |
| Market risk premium | 6.0 %, midpoint of 5.25–6.75 % | IDW FAUB recommendation, Sept 2025 |
| Beta | Industry unlevered beta (corrected for cash), relevered | Damodaran, Europe, Jan 2026 |
| Capital structure | Industry D/E at market values | Damodaran, Europe, Jan 2026 |
| Cost of debt | Risk-free rate + rating spread | Rating from the report (Beiersdorf: synthetic rating from interest coverage), spread from Damodaran |
| Tax rate | Effective tax rate of the year | Extracted metrics |

**Why industry beta and industry D/E.** A single company's regression beta is noisy, and book
values distort the capital structure. A peer-group beta and a capital structure at market values
are the standard way around both. Relevering uses Hamada: β_L = β_U × (1 + (1 − t) × D/E).

**Plausibility check against the impairment test.** IAS 36 requires the discount rates of the
goodwill impairment test. They are shown in every memo, not used as input:

| Company | Impairment test rates 2025 | WACC used here 2025 |
|---|---|---|
| SAP | 10.2 % to 11.7 % after tax (page 259) | 8.5 % |
| adidas | 11.7 % to 16.4 % before tax (page 343) | 9.1 % |
| Heidelberg Materials | 8.0 % to 8.9 % after tax for the largest CGUs (page 248) | 8.3 % |
| Beiersdorf | 8.7 % to 9.6 % before tax (page 260) | 6.9 % |

Heidelberg Materials fits. adidas and Beiersdorf disclose only pre-tax rates, which are higher by
construction. SAP's rates are 2 to 3 points higher, probably because it tests at segment level and
impairment tests are deliberately conservative. This is a real sensitivity: each percentage point
of WACC costs SAP EUR 525 million of 2025 EVA, so at 11 % EVA would be about EUR 1.3 billion
lower, still positive.

The calculation refuses to run while an input has no source.

## 6. Market view: what the share price assumes

MVA is the value the market adds on top of the capital invested. Splitting EV into current
operations value (today's EVA forever) and future growth value shows how much of the price
depends on EVA growing. At the end of 2025, EUR millions:

| Company | EV | MVA | Future growth value | Share of EV |
|---|---:|---:|---:|---:|
| SAP | 247,664 | 196,250 | 165,341 | 67 % |
| adidas | 34,596 | 24,653 | 17,017 | 49 % |
| Heidelberg Materials | 45,826 | 20,651 | 15,424 | 34 % |
| Beiersdorf | 16,400 | 11,162 | 2,063 | 13 % |

SAP's price rests mostly on growth; Beiersdorf's almost entirely on what it earns today. At the
end of 2024 Heidelberg Materials' future growth value was negative (−1,900): the market priced in
less than today's EVA. SAP's market cap includes treasury shares, because the report gives only
that figure; this overstates its EV slightly.

## 7. Cross-check with a company's own ROIC

Heidelberg Materials publishes its own ROIC (page 58): 10.4 % for 2025 and 9.9 % for 2024, on
NOPAT of 2,587 and invested capital of 24,601 for 2025. This project gets 10.0 % and 9.6 %, on
adjusted NOPAT of 2,513 and average capital of 25,168. The company's NOPAT and capital
definitions are not printed in enough detail to reconcile the last 0.4 points line by line;
direction and size agree.

## 8. Valuation date

The fiscal year 2025 reports are evaluated as of 31 December 2025. Market inputs are taken as of
that date, not as of today, so the analysis is consistent with the reports.

## 9. Known limitations

- Three adjustments, not Stern Stewart's full set (no deferred tax, no provisions, no marketing
  capitalization, no strategic investment hold-back).
- Beiersdorf's 2024 goodwill impairment is not normalized because it is not on its own line.
- SAP's 2021 R&D comes from the 2022 report and still includes Qualtrics (sold in 2023); later
  reports restated other years. Its weight in the 2024 R&D asset is one third and declining.
- Tax shield on interest not removed from operating taxes.
- One WACC for the whole group; no segment-level cost of capital.
- WACC uses the 10-year Bund yield instead of the full yield curve.
- The materiality threshold for R&D (2 % of revenue) and the definition of non-operating
  investments were set after Beiersdorf's report had been read. Beiersdorf is therefore not a
  fully blind test for the method; see [evaluation.md](evaluation.md).
- Gold values rest on this project's metric definitions; another analyst could define financial
  debt or non-operating investments differently.
