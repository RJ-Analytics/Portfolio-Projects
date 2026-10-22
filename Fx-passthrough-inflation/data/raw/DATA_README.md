# Raw data guide

**Everything here is simulated.** The series are built to look like what a Ugandan analyst would download from the central bank, the statistics
office and public sources (daily exchange rates, monthly CPI on two index bases, fiscal-year GDP, policy-rate decisions, oil and US prices), and
they carry the faults those downloads really have. They are **not** official statistics and must not be quoted as such. The simulation builds in a
pass-through of the exchange rate to consumer prices, so the results of this project demonstrate a method; they are not a finding about the real
economy. The window is October 2017 to December 2025 (the first quarter is only there so that lags exist for 2019Q1).

| File | What it is | Rows | Layout and problems |
|---|---|---|---|
| `ugx_usd_daily.csv` | Daily buying and selling rate, UGX per USD | 2,280 | Two date layouts (`02-Jan-2019` until 2021, `2022/01/03` after); numbers as text with commas; 25 duplicate dates; 117 Saturday rows that repeat Friday; 90 blank bank-holiday rows; a 15-day export gap (8-26 Mar 2021); 14 rows quoted as USD per UGX (about 0.00027); 6 rates with a misplaced decimal |
| `cpi_monthly.csv` | Monthly headline and core CPI | 111 | **Two index bases**: 2009/10=100 (ends Jun 2021) and 2016/17=100 (starts Jul 2020), 12 overlapping months; month labels in three styles (`Oct-17`, `2017-10`, `October 2017`); 12 months present twice (Provisional and Final); 1 index value with a misplaced decimal; 2 `n/a` cells |
| `brent_monthly.csv` | Brent crude, USD per barrel, monthly | 100 | 2 placeholder cells (`..`); 1 duplicated month |
| `us_cpi_monthly.csv` | US CPI index (foreign inflation), monthly | 99 | 1 missing cell (`-`); labels like `Oct 2017` |
| `gdp_quarterly_fiscal.csv` | Real GDP, UGX billion, by **fiscal** quarter (July-June year) | 62 | Three label styles (`FY2018/19 Q1`, `2018/19 Q1`, `Q1 FY18/19`); two vintages (First release, Revised) for 29 quarters; numbers with commas |
| `policy_rate_decisions.csv` | Central bank rate decisions | 13 | Dates in three layouts; rate sometimes `9.5%` and sometimes `9.5`; one duplicated decision |

## Problems you are expected to find (checklist)
1. Mixed date and month layouts (never guess day/month order).
2. Numbers stored as text, with thousands separators and placeholders (`n/a`, `..`, `-`).
3. Duplicates, and "same month, two statuses" (use Final, not Provisional).
4. Weekend and holiday rows with no real quote.
5. Wrong units in a block of rows (inverted exchange-rate quote).
6. Keying errors (misplaced decimals) that only show up against neighbouring values.
7. A gap in the export, and what it does to a quarterly average.
8. **An index rebase** that must be spliced using the overlap.
9. **Fiscal vs calendar quarters** (Uganda's year starts in July).
10. Data revisions (two vintages of GDP).
11. An irregular series (policy decisions) that must be turned into a quarterly average.

`reports/cleaning_log_*.csv` lists what each step found; every injected problem above is detected and counted there.
