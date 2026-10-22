"""Step 5 - test the series for stationarity before regressing (why the model uses growth rates, not levels).

Augmented Dickey-Fuller: H0 = unit root (non-stationary). KPSS: H0 = stationary. A series is called stationary only when
ADF rejects (p < 0.10) AND KPSS does not reject (p > 0.05); otherwise it is flagged. With about 30 quarters both tests have
low power, so the table is a guide, not a verdict.

Input : data/processed/analysis_dataset.csv
Output: reports/tables/stationarity_tests.csv ; reports/figures/07_stationarity.png
"""
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.stattools import adfuller, kpss
from config import PROCESSED, TABLES, FIGURES
import plot_style as ps

warnings.filterwarnings("ignore"); ps.setup(); P = ps.PALETTE
d = pd.read_csv(PROCESSED / "analysis_dataset.csv")
series = {
    "log exchange rate (level)": np.log(d.usd_ugx_avg), "depreciation (change)": d.d_fx,
    "log CPI, headline (level)": np.log(d.cpi_headline), "CPI inflation (change)": d.dl_cpi,
    "log CPI, core (level)": np.log(d.cpi_core), "core inflation (change)": d.dl_core,
    "log Brent (level)": np.log(d.brent_usd), "oil price change": d.dl_brent,
    "log US CPI (level)": np.log(d.us_cpi), "US inflation (change)": d.dl_uscpi,
    "output gap (HP cycle)": d.output_gap_pct,
}
rows = []
for name, s in series.items():
    s = s.dropna()
    a = adfuller(s, regression="c", maxlag=4, autolag="AIC"); k = kpss(s, regression="c", nlags="auto")
    stationary = (a[1] < 0.10) and (k[1] > 0.05)
    rows.append({"series": name, "n": len(s), "adf_stat": a[0], "adf_p": a[1], "adf_lags": a[2], "kpss_stat": k[0], "kpss_p_(capped_0.01-0.10)": k[1],
                 "verdict": "stationary" if stationary else ("unit root likely" if a[1] >= 0.10 and k[1] <= 0.05 else "ambiguous")})
t = pd.DataFrame(rows); t.round(3).to_csv(TABLES / "stationarity_tests.csv", index=False)
print(t.round(3).to_string(index=False))

fig, axs = plt.subplots(2, 2, figsize=(10, 6), sharex="col")
x = d.quarter
for ax, (col, ttl, tr) in zip(axs.ravel(), [("usd_ugx_avg", "Exchange rate, UGX per USD (level)", None), ("d_fx", "Depreciation, % per quarter", None),
                                        ("cpi_headline", "Headline CPI (level)", None), ("dl_cpi", "CPI inflation, % per quarter", None)]):
    ax.plot(x, d[col], color=P["primary"], lw=1.8); ax.set_title(ttl, fontsize=10)
    ax.set_xticks(range(0, len(x), 4)); ax.tick_params(axis="x", rotation=60, labelsize=7)
    key = {"usd_ugx_avg": "log exchange rate (level)", "d_fx": "depreciation (change)", "cpi_headline": "log CPI, headline (level)", "dl_cpi": "CPI inflation (change)"}[col]
    r = t[t.series == key].iloc[0]; ax.text(0.02, 0.92, f"ADF p = {r.adf_p:.2f}  ({r.verdict})", transform=ax.transAxes, fontsize=8, color=P["accent"])
fig.suptitle("Levels trend and wander; growth rates settle: so the model is estimated on growth rates", fontweight="bold")
fig.savefig(FIGURES / "07_stationarity.png"); plt.close(fig)
