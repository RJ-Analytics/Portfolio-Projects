# Cleaning decisions

Each row: what was found, what was decided, the alternative, and the effect. Counts come from `reports/cleaning_log_*.csv`.

| # | Finding | Decision | Alternative | Effect |
|---|---|---|---|---|
| 1 | Two date layouts in the exchange-rate file | Parse by explicit pattern; fail on any unparsed date | `pd.to_datetime` on everything (guesses day/month order) | 0 unparsed |
| 2 | Duplicate dates | Drop after asserting the rows are identical | Average them | 25 rows |
| 3 | Saturday rows that copy Friday | Drop | Keep (double-weights Fridays) | 117 rows |
| 4 | Bank-holiday rows with no rate | Drop (do not fill) | Carry the last rate forward | 90 rows. A quarterly average of actual quotes is unbiased; carrying forward adds stale values |
| 5 | Rates quoted as USD per UGX | Invert and swap buying/selling | Drop | 14 rows |
| 6 | Misplaced decimals in the rates | Correct by x10 or /10 only if the corrected value lies within 3% of the 21-day rolling median; otherwise the script stops | Drop; winsorise | 6 rows. Winsorising would leave a wrong value in the average |
| 7 | 15-day export gap in March 2021 | Keep; compute the quarter from the remaining 49 observations and record the count | Interpolate | Gap is under a quarter's coverage; minimum 40 observations enforced |
| 8 | Quarterly exchange rate | Average of daily mid rates (buy+sell)/2. End-of-quarter rate used as a robustness check | End-of-period only | Spec 13 in the robustness table |
| 9 | CPI months present as Provisional and Final | Keep Final | Average | 12 months |
| 10 | CPI decimal typo (x10) | Correct against the 5-month rolling median (within 5%) | Drop and interpolate | 1 value |
| 11 | CPI `n/a` cells | Linear interpolation inside a base's life, never across the base change | Drop the quarter | 2 values |
| 12 | **Index rebase** (2009/10 to 2016/17) | Scale the old series to the new base with the **mean ratio over the 12-month overlap**; use the new base wherever it exists | Chain-link on a single month (noisier); drop the old years | Ratio spread < 0.2%; growth rates correlate 0.96 (headline) and 0.93 (core) in the overlap |
| 13 | Quarterly CPI | Average of three months | End-of-quarter month | Standard convention; it smooths the series, which spreads effects over adjacent quarters |
| 14 | **Fiscal quarters** | Convert: FY Q1 = Jul-Sep, Q2 = Oct-Dec, Q3 = Jan-Mar, Q4 = Apr-Jun, for three label styles | Treat labels as calendar quarters (shifts the output gap by two quarters) | 62 rows |
| 15 | GDP vintages | Use the latest (Revised); keep First release only where nothing newer exists | Use first release | 29 dropped; 4 recent quarters stay first-release |
| 16 | Output gap | HP filter, lambda = 1600, on log GDP | Linear trend | Two-sided filter uses future data; acceptable for a control, noted as a limitation |
| 17 | Irregular policy decisions | Daily step function, averaged by quarter | Value at quarter end | 12 decisions |
| 18 | Brent and US CPI gaps | Linear interpolation of single months | Drop | 2 + 1 values |

## Consequences
* **The splice adds noise.** The two index bases do not grow identically in the overlap (correlation below 1), so inflation before mid-2020 carries a
  little extra measurement error. It biases estimates toward zero rather than inventing a relationship.
* **Quarterly averaging smooths CPI**, so the pass-through profile is a little more spread out than month-by-month data would show.
* **Nothing was dropped silently**: every removal, correction and fill is counted in the logs.
