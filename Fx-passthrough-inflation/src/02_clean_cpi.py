"""Step 2 - clean the monthly CPI export, splice the two index bases, build quarterly headline and core CPI.

The statistics office rebased the index: the 2009/10=100 series stops in June 2021 and the 2016/17=100 series starts in July 2020, so
the two overlap for 12 months. We scale the old series to the new base with the average ratio in the overlap.

Input : data/raw/cpi_monthly.csv
Output: data/processed/cpi_monthly_clean.csv, cpi_quarterly.csv ; reports/cleaning_log_cpi.csv ; reports/figures/02_cpi_splice.png
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import RAW, PROCESSED, REPORTS, FIGURES, CPI_BASE_OVERLAP
from utils import parse_months, to_number, Log
import plot_style as ps

ps.setup(); P = ps.PALETTE; log = Log()
raw = pd.read_csv(RAW / "cpi_monthly.csv", dtype=str, keep_default_na=False)
log.note("read", "rows in the export", len(raw))
cols = {"Headline_2009_10": "head_old", "Core_2009_10": "core_old", "Headline_2016_17": "head_new", "Core_2016_17": "core_new"}
df = pd.DataFrame({"month": parse_months(raw.Month), "status": raw.Status.str.strip()})
for k, v in cols.items(): df[v] = to_number(raw[k])
log.note("months", "labels in three layouts (Oct-17 / 2017-10 / October 2017) parsed", len(df))
log.note("na", "cells with 'n/a' set to missing", raw[list(cols)].isin(["n/a"]).sum().sum())

# 1. Final beats Provisional when a month appears twice
n = df.duplicated("month").sum()
df["rank"] = df.status.map({"Final": 0, "Provisional": 1}); df = df.sort_values(["month", "rank"]).drop_duplicates("month").drop(columns="rank")
log.note("revisions", "provisional rows dropped because a final row exists for the month", n)
df = df.sort_values("month").set_index("month")
assert len(df) == (df.index.max() - df.index.min()).n + 1, "a month is missing"

# 2. decimal-point typos (x10): compare with the median of the same series' neighbours
fixed = 0
for c in cols.values():
    s = df[c]; med = s.rolling(5, center=True, min_periods=2).median(); r = s / med
    for m in s.index[(r > 3) | (r < 1 / 3)]:
        f = 10 if r[m] > 3 else 0.1
        if abs(s[m] / f / med[m] - 1) < 0.05: df.loc[m, c] = s[m] / f; fixed += 1
        else: df.loc[m, c] = np.nan
log.note("outliers", "index values with a misplaced decimal, corrected", fixed)

# 3. interpolate isolated missing months inside each base's life (not across the base change)
filled = 0
for c in cols.values():
    s = df[c]; first, last = s.first_valid_index(), s.last_valid_index()
    inner = s.loc[first:last]; n0 = inner.isna().sum(); df.loc[first:last, c] = inner.interpolate(); filled += n0
log.note("interpolate", "isolated missing months filled by linear interpolation", filled)

# 4. splice: scale the old base to the new base using the overlap
lo, hi = pd.Period(CPI_BASE_OVERLAP[0], "M"), pd.Period(CPI_BASE_OVERLAP[1], "M")
ov = df.loc[lo:hi]; assert len(ov) == 12 and ov[list(cols.values())].notna().all().all()
out = pd.DataFrame(index=df.index)
splice_info = []
for name in ("head", "core"):
    ratio = (ov[f"{name}_new"] / ov[f"{name}_old"]); factor = ratio.mean()
    out[name] = df[f"{name}_new"].fillna(df[f"{name}_old"] * factor)
    # consistency check: do the two bases agree on month-on-month growth in the overlap?
    g_old, g_new = np.log(ov[f"{name}_old"]).diff().dropna(), np.log(ov[f"{name}_new"]).diff().dropna()
    splice_info.append({"series": name, "factor": round(factor, 4), "ratio_min": round(ratio.min(), 4), "ratio_max": round(ratio.max(), 4),
                        "corr_mom_growth_in_overlap": round(float(np.corrcoef(g_old, g_new)[0, 1]), 3)})
    log.note("splice", f"{name}: months taken from the rescaled old base", int(df[f"{name}_new"].isna().sum()))
pd.DataFrame(splice_info).to_csv(REPORTS / "tables" / "cpi_splice_check.csv", index=False)
print(pd.DataFrame(splice_info).to_string(index=False))
out.index.name = "month"; out.to_csv(PROCESSED / "cpi_monthly_clean.csv")

# 5. quarterly average (the usual convention for quarterly CPI)
q = out.groupby(out.index.asfreq("Q")).agg(["mean", "size"]); assert (q.xs("size", axis=1, level=1) == 3).all().all()
qc = pd.DataFrame({"quarter": q.index.astype(str), "cpi_headline": q[("head", "mean")].values, "cpi_core": q[("core", "mean")].values})
qc.to_csv(PROCESSED / "cpi_quarterly.csv", index=False); log.note("quarterly", "quarters built from three monthly values each", len(qc)); log.save(REPORTS / "cleaning_log_cpi.csv")

fig, axs = plt.subplots(1, 2, figsize=(11, 4))
ax = axs[0]
ax.plot(df.index.to_timestamp(), df.head_old, color=P["grey"], label="Old base (2009/10=100)"); ax2 = ax.twinx(); ax2.grid(False)
ax2.plot(df.index.to_timestamp(), df.head_new, color=P["accent"], label="New base (2016/17=100)")
ax.axvspan(lo.to_timestamp(), hi.to_timestamp(), color=P["light"], alpha=.6); ax.set_title("Two index bases, 12 months of overlap")
ax.set_ylabel("old base"); ax2.set_ylabel("new base"); ax.legend(loc="upper left", frameon=False, fontsize=8); ax2.legend(loc="lower right", frameon=False, fontsize=8)
yoy = 100 * (np.log(qc.set_index("quarter").cpi_headline).diff(4)); yc = 100 * (np.log(qc.set_index("quarter").cpi_core).diff(4))
axs[1].plot(yoy.index, yoy, color=P["primary"], label="Headline"); axs[1].plot(yc.index, yc, color=P["accent"], label="Core")
axs[1].set_xticks(range(0, len(yoy), 4)); axs[1].tick_params(axis="x", rotation=60, labelsize=7); axs[1].set_ylabel("% year on year"); axs[1].legend(frameon=False)
axs[1].set_title("Spliced CPI inflation")
fig.savefig(FIGURES / "02_cpi_splice.png"); plt.close(fig)
