# Model and method

## The model
```
pi[t] = a + sum_{k=0..4} b_k * dep[t-k] + c1*oil[t] + c2*oil[t-1] + c3*usinfl[t] + c4*gap[t] + e[t]
```
* `pi` = 100 x change in ln(CPI), quarter on quarter. `dep` = 100 x change in ln(UGX per USD): positive means the shilling weakens.
* Because both are scaled the same way, `b_k` reads as **percentage points of CPI per 1% depreciation**.
* **Cumulative pass-through** = b0+b1+b2+b3+b4: the total effect on the price level after a year. **Peak lag** = the k with the largest b_k.
* Four lags = a year, a common choice for quarterly pass-through; the robustness script tests 0 to 6.

## Why these controls
* Oil (USD Brent, current and lagged): imported fuel prices move CPI independent of the shilling.
* US inflation: a proxy for imported-goods prices in dollars.
* Output gap: domestic demand pressure.
Without them the estimate is no longer distinguishable from zero (-0.13): global inflation rose in 2021-22 while the shilling strengthened, so the
raw correlation points the wrong way. That is the main fragility of the result.

## Inference
Quarterly inflation is autocorrelated, so ordinary standard errors are too small. We use **Newey-West HAC** standard errors with Bartlett weights,
truncation 3 (= floor(4 x (n/100)^(2/9)) for n = 28), small-sample correction n/(n-k), and t critical values with n-k degrees of freedom (n = 28, k = 10).
The standard error of the cumulative effect uses the full covariance: `sqrt(w' V w)` with `w` a vector of ones over the lag coefficients.
With 28 observations the interval is wide (0.08 to 0.54): take it seriously.

## Diagnostics (`reports/tables/model_diagnostics.csv`)
R-squared 0.80 (adjusted 0.70); Durbin-Watson 1.30 and Breusch-Godfrey p = 0.04 (some autocorrelation: the reason for HAC); Breusch-Pagan p = 0.62 (no sign
of heteroskedasticity); RESET p = 0.63 (no sign of misspecification); Jarque-Bera p = 0.36 (residuals consistent with normality).

## What the robustness checks cover (`r/02_robustness.R`)
| Check | Result |
|---|---|
| Exclude 2020 (the shock) | 0.32 (24 quarters); excluding only the lockdown quarters: 0.26 |
| Add a COVID dummy | 0.26 |
| Exclude 2022 | 0.36 |
| 2, 3, 5, 6 lags | 0.18, 0.29, 0.37, 0.44: grows with lag length because more lags are summed; peak stays at lag 2 |
| End-of-quarter exchange rate | 0.31 |
| Add policy-rate change | 0.31 |
| Core CPI instead of headline | 0.21 (food crops and energy move more with the shilling than the core basket) |
| No controls / oil only | -0.13 / -0.03: the controls matter |
| Leave one year out | 0.15 to 0.37; the low end is when 2024 is removed |
| Placebo: future depreciation (led two quarters) | 0.20, interval -0.08 to 0.47: not significant, but not zero either |

Lag selection (common sample): AIC is lowest at 6 lags (21.1) with 3 lags (22.1) close behind and 4 lags at 23.8, so the choice of 4 is defensible but not
uniquely supported by the criteria.

## Limitations
* 28 quarterly observations is small: wide intervals, and the result leans on a few episodes.
* A distributed-lag model with controls is a conditional correlation, not a proven causal effect; the exchange rate is partly driven by the same shocks
  that move prices.
* Quarterly averaging, the HP output gap (two-sided filter) and the index splice each add some measurement error.
* **Simulated data with the pass-through built in**: the project shows the method works, not what the real value is.
