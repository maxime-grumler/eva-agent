# Methodology

How the numbers are calculated, and the judgment calls behind them.

## 1. Formulas

| Measure | Formula |
|---|---|
| NOPAT | EBIT × (1 − effective tax rate) |
| Capital | Equity + financial debt + leases − cash − non-operating investments |
| ROIC | NOPAT / average capital |
| EVA | NOPAT − WACC × average capital |
| WACC | E/(D+E) × (r_f + β × MRP) + D/(D+E) × r_d × (1 − t) |
| EVA Momentum | ΔEVA / prior-year revenue |
| MVA | Enterprise value − capital |
| Future growth value | Enterprise value − (capital + EVA / WACC) |

Inputs: 12 numbers per year read from each report (`config/metrics.yaml`), 2023 opening balances
and older R&D from earlier reports (`data/gold/history.csv`), and WACC and market inputs with
sources (`config/assumptions.yaml`).

## 2. Key choices

- **Capital matches profit.** NOPAT contains no financial income, so cash and financial
  investments (securities, equity stakes) are taken out of capital. This matters most for
  Beiersdorf: with its EUR 3.1 billion of securities left in, ROIC would be 12 % instead of 20 %.
- **Leases are debt** (IFRS 16), and taken from the notes so they are not counted twice.
- **Goodwill stays in capital:** investors paid for it and expect a return on it.
- **Average capital** in both years.
- **IFRS figures**, not the companies' own "non-IFRS" figures.

## 3. From reported to adjusted EVA

Three adjustments in the spirit of Stern Stewart's EVA, each shown as its own step:

1. **Financial investments out of capital** (see above).
2. **One-offs normalized.** Only where the company shows them on their own line above EBIT
   (SAP: restructuring; Heidelberg Materials: "additional ordinary result", incl. goodwill
   impairments). Added back to profit after tax; the cost stays in capital.
3. **R&D treated as an investment:** capitalized and written off over 3 years, only where R&D is
   at least 2 % of revenue (SAP, Beiersdorf).

Effect on 2025 EVA, EUR millions:

| Company | Reported | Financial investments | One-offs | R&D | Adjusted |
|---|---:|---:|---:|---:|---:|
| SAP | 2,982 | +688 | −175 | −866 | 2,629 |
| adidas | 684 | +14 | 0 | 0 | 698 |
| Heidelberg Materials | 261 | +10 | +162 | 0 | 432 |
| Beiersdorf | 412 | +232 | 0 | −17 | 627 |

## 4. WACC

Built from sourced inputs, never by the AI: 10-year Bund yield 2.85 % (31 Dec 2025), market risk
premium 6.0 % (IDW), industry beta and industry debt ratio from Damodaran (Europe, Jan 2026),
cost of debt from the company's rating.

Check against the rates the companies use for their own goodwill tests:

| Company | Own test rates 2025 | WACC here |
|---|---|---:|
| SAP | 10.2–11.7 % after tax | 8.5 % |
| adidas | 11.7–16.4 % before tax | 9.1 % |
| Heidelberg Materials | 8.0–8.9 % after tax | 8.3 % |
| Beiersdorf | 8.7–9.6 % before tax | 6.9 % |

SAP's and Beiersdorf's WACC are lower than their own rates. Each point of WACC costs SAP
EUR 525 million of EVA; at 11 % its EVA would still be positive.

**Cross-check:** Heidelberg Materials reports its own ROIC of 10.4 % for 2025 (page 58); this
project gets 10.0 %.

## 5. How the AI was tested

Measured with Claude Opus 5.5 on 15 Dec 2026; raw results in [`data/results`](../data/results).

- **Reading numbers:** 96 / 96 correct against hand-checked reference values
  ([`data/gold`](../data/gold)).
- **Checks:** 542 numbers were broken on purpose. 80 % are caught: wrong units and invented
  numbers always, wrong pages 96 %, the other year's number 76 %, a number from the neighbouring
  line or a sum with a missing part never.
- **Limits of the quote check:** a quote that is not verbatim passes if its numbers and 85 % of its
  words are on the page. On the income statement and balance sheet it must also match the numbers
  and label of one table row (added after the measurements above). Note pages have no parsed rows,
  so an invented label in front of real numbers could still pass there.
- **Questions:** the agent with tools answers 31 / 32, the same model without tools 17 / 32. The
  model without tools sees the income statement, the balance sheet and eight search hits per
  company. Of its 15 misses, 9 are "not available" because numbers from the notes (debt, leases,
  investments, R&D) were not in what it saw, and 6 use a different or incomplete set of inputs. The
  comparison shows the value of checked inputs, not that the model calculates badly. A baseline
  with the same inputs but no tools has not been run.
- **What the question score means:** for 20 of the 32 questions, the expected answer comes from the
  same finance code the agent's tools call. These test whether the agent picks the right tool and
  reads the result correctly, not whether the method is right; unit tests cover the formulas.
- **Caveats:** four companies, two years. Beiersdorf was added later as a test company, but the
  PDF parser needed one fix for it. The agent's newer tools were built after seeing which
  questions failed. The run used offline mode (Claude Code subagents answered exported
  requests), so cost and speed are not measured.

**Missing inputs:** the one-off result and R&D count as zero only if the extraction reports that
the report has no such line, and the memo says so. If a value was rejected by the checks, or found
for one year only, the calculation stops.

## 6. Limitations

- Only three adjustments; one-offs are only normalized where the company shows them on their
  own line (Beiersdorf's 2024 goodwill impairment is therefore not).
- Effective tax rate, including one-off tax effects; tax shield on interest not removed.
- Two years per company; EVA Momentum rests on a single change.
- SAP's 2021 R&D still includes Qualtrics (sold 2023).
- The 2 % R&D threshold and the definition of financial investments were set after reading
  Beiersdorf's report.

## 7. Sources

- G. Bennett Stewart III, *The Quest for Value* (1991): EVA and its adjustments.
- G. Bennett Stewart III, *Best-Practice EVA* (2013), and "EVA Momentum: The One Ratio That
  Tells the Whole Story", *Journal of Applied Corporate Finance* (2009).
- Koller, Goedhart, Wessels (McKinsey), *Valuation*: NOPAT, invested capital, excess cash.
- Aswath Damodaran, NYU Stern: industry betas, debt ratios, rating spreads, R&D capitalization.
- IDW (Institut der Wirtschaftsprüfer): market risk premium recommendation.
- IFRS 16 (leases) and IAS 36 (impairment tests).

The concrete choices (2 % R&D threshold, 3-year R&D life, one-offs only with their own line) are
this project's own, not Stern Stewart's client methodology, which is not public.
