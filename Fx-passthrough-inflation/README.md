# How much of a weaker currency reaches shop prices

**Exchange-rate pass-through to consumer inflation: Python · R · Excel**
*Author: [Your name] · Data: fully simulated · Quarterly series, 2019 - 2025*

When the shilling weakens, how much of it shows up in consumer prices, and how soon? This project cleans six messy macro downloads (daily exchange
rates, CPI on two index bases, fiscal-year GDP, oil, US prices, policy-rate decisions), aligns them on a quarterly calendar, tests them for
stationarity, estimates a **distributed-lag model** in R with robust confidence bands, stress-tests the answer, and packages it as an Excel sensitivity
table a non-specialist can use.

## Result

| | |
|---|---|
| **Pass-through** (effect on CPI after a year, per 1% depreciation) | **0.31** (95% interval 0.08 to 0.54) |
| **Timing** | Peak at **two quarters**; about 61% of the effect has arrived by +2 quarters and 94% by +3. Almost nothing in the quarter of the move |
| **Excluding the 2020 shock** | 0.32: stable. Excluding only the lockdown quarters: 0.26 |
| **A 10% depreciation** | adds about 3.1 percentage points to the price level over a year (range 0.8 to 5.4) |
| **Core CPI** | 0.21: smaller and flatter than headline |

![Lag profile](reports/figures/03_lag_profile.png)

Why timing matters: prices barely respond in the quarter of the shock, and the biggest effect lands two quarters later, so a policymaker waiting for
inflation to appear reacts to a shock that has mostly already happened.

**Where the estimate is not stable (also in the repo, on purpose):** it depends on the controls (without oil, foreign inflation and the output gap it
falls to -0.13, because global inflation rose while the shilling strengthened in 2021-22); it grows with lag length (0.18 with 2 lags, 0.44 with 6); leaving
out 2024 cuts it to 0.15; a placebo using *future* depreciation gives 0.20 (interval -0.08 to 0.47). With 28 quarters, use the range, not the point.

![Robustness](reports/figures/06_robustness_forest.png)

More charts: [cumulative pass-through](reports/figures/04_cumulative_passthrough.png) · [model fit](reports/figures/05_model_fit.png) ·
[stationarity](reports/figures/07_stationarity.png) · [FX cleaning](reports/figures/01_fx_cleaning.png) · [CPI splice](reports/figures/02_cpi_splice.png)

## How it is built

```
raw downloads (6 files, every one with problems)
  -> 01  exchange rate: dates, duplicates, weekends, holidays, inverted quotes, decimal errors  -> quarterly average   (Python)
  -> 02  CPI: provisional vs final, decimal typo, splice of the 2009/10 and 2016/17 index bases                          (Python)
  -> 03  oil, US CPI, GDP (fiscal -> calendar quarters, HP output gap), policy rate                                     (Python)
  -> 04  one quarterly dataset, 28-quarter estimation sample, sanity checks                                              (Python)
  -> 05  stationarity tests (ADF, KPSS): why the model uses growth rates                                                 (Python)
  -> r/  distributed-lag model, Newey-West intervals, diagnostics, robustness, placebo                                   (R)
  -> 06  Excel workbook: tidy data, R estimates, one-page sensitivity                                                    (Excel)
  -> tests/  independent Python estimate reproduces the R results to 1e-6                                                (18 checks)
```
**Start with [`docs/01_step_by_step_guide.md`](docs/01_step_by_step_guide.md).**

## Run it
```bash
pip install -r requirements.txt            # Python
# R >= 4.2:  install.packages(c("sandwich","lmtest","tseries","ggplot2"))   (r/packages.txt)
python run_all.py                          # about a minute; ends with the R-vs-Python check
```
Without R, `run_all.py` writes the baseline tables from Python so the Excel step still works; the robustness tables and figures 03-06 need R.

## Repository layout
```
data/raw/        six simulated downloads + DATA_README.md (every problem listed)
src/             01-06 Python scripts, config.py, utils.py, model_python.py
r/               00_helpers.R, 01_distributed_lag.R, 02_robustness.R, packages.txt
excel/           passthrough_workbook.xlsx (Sensitivity, Coefficients, Robustness, Data, Checks)
reports/         figures/, tables/ (coefficients, diagnostics, robustness, stationarity), cleaning logs
docs/            step-by-step guide, cleaning decisions, model and method, interpreting results, GitHub guide
tests/           check_python_vs_r.py
```

## Cleaning highlights (all counted in `reports/cleaning_log_*.csv`)
Two date layouts parsed without guessing; 25 duplicate dates, 117 stale Saturday rows and 90 holiday rows removed; 14 inverted quotes and 6 decimal
errors repaired against a rolling median; two CPI index bases spliced on a 12-month overlap (ratio spread under 0.2%); GDP converted from a July-June
fiscal year to calendar quarters across three label styles; first-release GDP replaced by revisions; irregular policy decisions turned into a quarterly average.

## Limitations
* **Simulated data with the pass-through built in.** The project demonstrates the method; 0.31 is not Uganda's pass-through and must not be quoted as such.
* 28 quarterly observations: wide intervals, results lean on a few episodes.
* A conditional correlation from a distributed-lag model, not proof of causation.
* Quarterly averaging, the HP output gap (a two-sided filter) and the index splice add measurement error.

## Tools
Python (pandas, statsmodels, matplotlib, openpyxl) · R (sandwich, lmtest, tseries, ggplot2) · Excel (formulas, data validation, charts).

## Licence
MIT. See `LICENSE`.
