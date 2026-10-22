"""Step 4 - align every series on the quarter and build the analysis dataset.

Output: data/processed/analysis_dataset.csv   one row per quarter 2017Q4-2025Q4 (33), with log-differences in percent
        reports/tables/dataset_checks.csv
Variable names:  dl_x = 100 x change in the natural log of x (about the % change)
                 d_fx   depreciation of the shilling (positive = more shillings per dollar)
"""
import numpy as np
import pandas as pd
from config import PROCESSED, TABLES, REPORTS, SAMPLE_START, SAMPLE_END, N_LAGS, COVID_QUARTERS
from utils import Log

log = Log()
parts = {"fx": pd.read_csv(PROCESSED / "fx_quarterly.csv"), "cpi": pd.read_csv(PROCESSED / "cpi_quarterly.csv"),
         "brent": pd.read_csv(PROCESSED / "brent_quarterly.csv"), "us": pd.read_csv(PROCESSED / "us_cpi_quarterly.csv"),
         "gdp": pd.read_csv(PROCESSED / "gdp_quarterly.csv"), "pol": pd.read_csv(PROCESSED / "policy_rate_quarterly.csv")}
d = parts["fx"][["quarter", "usd_ugx_avg", "usd_ugx_eop", "n_obs", "daily_vol_pct"]]
for k in ("cpi", "brent", "us", "gdp", "pol"):
    before = len(d); d = d.merge(parts[k], on="quarter", how="inner"); assert len(d) == before, f"{k} lost quarters in the merge"
d = d.rename(columns={"n_obs": "fx_obs"}).sort_values("quarter").reset_index(drop=True)
log.note("merge", "quarters after joining 6 sources", len(d))

dl = lambda s: 100 * np.log(s).diff()
d["d_fx"] = dl(d.usd_ugx_avg); d["d_fx_eop"] = dl(d.usd_ugx_eop)
d["dl_cpi"] = dl(d.cpi_headline); d["dl_core"] = dl(d.cpi_core)
d["dl_brent"] = dl(d.brent_usd); d["dl_uscpi"] = dl(d.us_cpi)
d["yoy_cpi"] = 100 * np.log(d.cpi_headline).diff(4)
d["covid"] = d.quarter.isin(COVID_QUARTERS).astype(int)
idx = d.index[d.quarter == SAMPLE_START][0]
d["in_sample"] = (d.index >= idx) & (d.quarter <= SAMPLE_END)
need = ["d_fx", "dl_cpi", "dl_core", "dl_brent", "dl_uscpi", "output_gap_pct", "d_policy_rate"]
samp = d[d.in_sample]
assert len(samp) == 28 and samp[need].notna().all().all(), "estimation sample has gaps"
first_lag = d.index[d.in_sample][0] - N_LAGS
assert d.loc[first_lag:, "d_fx"].notna().all(), f"exchange-rate lags are not available back to {d.quarter[first_lag]}"
log.note("sample", "estimation quarters (2019Q1-2025Q4), each with all %d exchange-rate lags available" % N_LAGS, len(samp))
d.round(6).to_csv(PROCESSED / "analysis_dataset.csv", index=False)

# --- sanity checks that would catch a silent unit or alignment error ----------------------------------------------------------------
chk = pd.DataFrame([
    ("sd of quarterly depreciation, % (expect 1-4)", samp.d_fx.std()),
    ("largest quarterly depreciation, %", samp.d_fx.max()), ("largest quarterly appreciation, %", samp.d_fx.min()),
    ("mean quarterly CPI inflation, % (expect 0.5-2)", samp.dl_cpi.mean()), ("sd of quarterly CPI inflation, %", samp.dl_cpi.std()),
    ("correlation: depreciation vs CPI inflation (same quarter)", samp.d_fx.corr(samp.dl_cpi)),
    ("correlation: depreciation lagged 2 vs CPI inflation", d.d_fx.shift(2)[d.in_sample].corr(samp.dl_cpi)),
    ("lowest FX observations in a quarter", d.fx_obs.min()), ("output gap range low, %", samp.output_gap_pct.min())], columns=["check", "value"])
chk.round(3).to_csv(TABLES / "dataset_checks.csv", index=False); print(chk.round(3).to_string(index=False)); log.save(REPORTS / "cleaning_log_dataset.csv")
