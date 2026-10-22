"""Python replica of the main R model (statsmodels, Newey-West HAC). Used for two things:
  * tests/check_python_vs_r.py proves the R and Python estimates agree;
  * `python src/model_python.py --write` writes the baseline R tables if R is not installed (so the Excel step can still run).
"""
import sys
import numpy as np
import pandas as pd
import statsmodels.api as sm
from config import PROCESSED, TABLES, N_LAGS, NW_LAGS

CONTROLS = ["dl_brent", "dl_brent_l1", "dl_uscpi", "output_gap_pct"]


def fit_dl(dep="dl_cpi", K=N_LAGS, controls=None, drop_years=None):
    d = pd.read_csv(PROCESSED / "analysis_dataset.csv"); controls = CONTROLS if controls is None else controls
    X = pd.DataFrame({f"fx_l{k}": d.d_fx.shift(k) for k in range(K + 1)})
    d["dl_brent_l1"] = d.dl_brent.shift(1); X = pd.concat([X, d[[c for c in controls]]], axis=1); X = sm.add_constant(X)
    m = d.in_sample.copy()
    if drop_years: m &= ~d.quarter.str[:4].isin([str(y) for y in drop_years])
    r = sm.OLS(d.loc[m, dep], X[m]).fit(cov_type="HAC", cov_kwds={"maxlags": NW_LAGS, "use_correction": True, "kernel": "bartlett"})
    names = [f"fx_l{k}" for k in range(K + 1)]; b = r.params[names]; V = r.cov_params().loc[names, names].values
    t = r.df_resid and __import__("scipy.stats", fromlist=["t"]).t.ppf(0.975, r.df_resid)
    se = np.sqrt(np.diag(V)); tab = pd.DataFrame({"lag": range(K + 1), "coef": b.values, "se": se, "ci_lo": b.values - t * se, "ci_hi": b.values + t * se})
    cum = []
    for h in range(K + 1):
        w = np.r_[np.ones(h + 1), np.zeros(K - h)]; est = w @ b.values; s = np.sqrt(w @ V @ w); cum.append((h, est, s, est - t * s, est + t * s))
    cum = pd.DataFrame(cum, columns=["horizon", "cumulative", "se", "ci_lo", "ci_hi"])
    return tab, cum, int(m.sum()), r


if __name__ == "__main__":
    tab, cum, n, r = fit_dl()
    print(tab.round(4).to_string(index=False)); print(cum.round(4).to_string(index=False))
    if "--write" in sys.argv:
        tab.assign(t=tab.coef / tab.se).to_csv(TABLES / "lag_coefficients.csv", index=False); cum.to_csv(TABLES / "cumulative_passthrough.csv", index=False)
        print("wrote baseline tables from Python (R not used)")
