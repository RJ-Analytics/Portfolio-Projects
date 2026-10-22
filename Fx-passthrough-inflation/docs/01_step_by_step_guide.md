# Step-by-step guide: from messy downloads to a pass-through estimate

Follow this in order. Each step says what you do, why, how, and what you should see, so you can check yourself or explain it in an interview.

## 0. Set up
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# R (4.2+) with: install.packages(c("sandwich","lmtest","tseries","ggplot2"))   (see r/packages.txt)
python run_all.py                                        # everything below, about a minute
```
Run one step alone with `cd src && PYTHONPATH=. python 01_clean_fx.py` (PowerShell: `$env:PYTHONPATH="."`) and `Rscript r/01_distributed_lag.R` from the project root.

**The question.** When the shilling weakens, how much of it reaches consumer prices, and how quickly? Why it matters: if the effect peaks two quarters later,
a central bank that waits for inflation to show up reacts late.

## 1. Read the raw files before cleaning (`data/raw/DATA_README.md`)
Open each file. Note the layout of every date column, which numbers are text, and which series change base or calendar. Write down what you expect to
break. (Expected: the CPI rebase and the July fiscal year are the two traps that silently ruin a time-series model.)

## 2. Clean the exchange rate - `src/01_clean_fx.py`
| Sub-step | Why it matters |
|---|---|
| Parse two date layouts without letting pandas guess | `03/04/2019` can be March or April; guessing silently corrupts a time series |
| Drop 25 duplicate dates (after proving they are identical), 117 Saturday rows, 90 holiday rows | Stale rows weight a quarter's average wrongly |
| Invert 14 rows quoted as USD per UGX | A rate of 0.00027 averaged with 3,700 gives nonsense |
| Fix 6 decimal-point errors by comparing each rate with its 21-day rolling median | A single x10 error shifts that quarter's average by about 14% |
| Flag the 15-day export gap and compute a quarterly average and the number of observations behind it | Check every quarter has at least 40 observations (the minimum here is 49) |

**Check yourself:** `reports/cleaning_log_fx.csv` reports 6, 14, 25, 117 and 90, and `fx_quarterly.csv` has 33 quarters.

## 3. Clean and splice the price index - `src/02_clean_cpi.py`
Parse three month-label styles, keep Final over Provisional, fix the decimal typo, interpolate the two `n/a` months, then **splice the two index bases**:
scale the old series to the new base with the average ratio over the 12 overlapping months. The script prints a check: the ratio varies by less than
0.2% across the overlap and the month-on-month growth in the two bases correlates 0.96 (headline). Quarterly CPI is the average of its three months.

![CPI splice](reports/figures/02_cpi_splice.png)

## 4. Clean the control series - `src/03_clean_other_series.py`
Brent oil and US CPI (placeholders interpolated), **GDP converted from fiscal to calendar quarters** (FY2018/19 Q1 = Jul-Sep 2018 = 2018Q3) using the
latest vintage, an HP-filter output gap, and the policy rate turned from irregular decisions into a time-weighted quarterly average.
Why these controls: oil and foreign inflation move prices whether or not the shilling does; the output gap captures domestic demand. Leave them out and
the exchange rate takes the blame (or credit) for what they do (see the robustness result in `docs/04_interpreting_results.md`).

## 5. Build one dataset - `src/04_build_dataset.py`
Join six sources by quarter (an inner join that asserts no quarter is lost), compute 100 x log differences, mark the 28-quarter estimation sample
(2019Q1-2025Q4) and assert that every exchange-rate lag exists. It also writes sanity checks (`dataset_checks.csv`): depreciation has a standard
deviation of 1.6% a quarter and CPI inflation averages 1.3% a quarter: sensible magnitudes, which catches silent unit errors.

## 6. Test for stationarity - `src/05_stationarity.py`
Levels of the exchange rate and CPI trend (ADF cannot reject a unit root); their growth rates are stationary. Regressing one trending series on
another produces spurious relationships, so the model uses growth rates. With about 30 quarters the tests have low power: the table says so.

![Stationarity](reports/figures/07_stationarity.png)

## 7. Estimate the distributed-lag model - `r/01_distributed_lag.R`
```
CPI inflation[t] = a + b0*dep[t] + b1*dep[t-1] + ... + b4*dep[t-4] + oil[t] + oil[t-1] + US inflation[t] + output gap[t] + e[t]
```
Pass-through = b0+...+b4. Standard errors are Newey-West (HAC) because the residuals show some autocorrelation (Breusch-Godfrey p = 0.04). Result: **0.31**
(95% interval 0.08 to 0.54), peak at lag 2. Details in `docs/03_model_and_method.md`.

![Lag profile](reports/figures/03_lag_profile.png)
![Cumulative](reports/figures/04_cumulative_passthrough.png)

## 8. Stress the result - `r/02_robustness.R`
Fourteen specifications, leave-one-year-out, lag selection by AIC/BIC and a placebo. The estimate is stable when 2020 is excluded (0.32), but it
depends on the controls and on lag length, and one year (2024) moves it a lot. Say so; see `docs/04_interpreting_results.md`.

![Robustness](reports/figures/06_robustness_forest.png)

## 9. Package it for a non-specialist - `excel/passthrough_workbook.xlsx`
Tidy dataset, the R coefficients as inputs, and a **Sensitivity** sheet: change the size of the depreciation or the model specification and read the
price effect quarter by quarter, with a low/high range. Everything downstream of the pasted R numbers is a formula; the Checks sheet must read OK.

## 10. Prove the two languages agree - `tests/check_python_vs_r.py`
An independent statsmodels estimate reproduces the R coefficients, standard errors and intervals to 1e-6 (18 checks). If they disagree, one of them is wrong.

## If something does not match
| Symptom | Likely cause |
|---|---|
| `a quarter has too few observations` | The FX cleaning dropped too much (check the holiday and weekend counts) |
| `exchange-rate lags are not available` | The raw FX series must start in 2017Q4 so 2019Q1 has four lags |
| R cannot find `sandwich` etc. | Install the packages in `r/packages.txt` |
| Excel shows blanks | Open in Excel to recalculate, or run `run_all.py` with LibreOffice installed |
