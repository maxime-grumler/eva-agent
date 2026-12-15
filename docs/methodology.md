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

## 5. Limitations

- Only three adjustments; one-offs are only normalized where the company shows them on their
  own line (Beiersdorf's 2024 goodwill impairment is therefore not).
- Effective tax rate, including one-off tax effects; tax shield on interest not removed.
- Two years per company; EVA Momentum rests on a single change.
- SAP's 2021 R&D still includes Qualtrics (sold 2023).
- The 2 % R&D threshold and the definition of financial investments were set after reading
  Beiersdorf's report.
