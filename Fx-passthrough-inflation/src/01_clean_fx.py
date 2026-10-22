"""Step 1 - clean the daily UGX/USD quote file into a daily mid-rate series and a quarterly average.

Input : data/raw/ugx_usd_daily.csv
Output: data/processed/fx_daily_clean.csv, fx_quarterly.csv ; reports/cleaning_log_fx.csv ; reports/figures/01_fx_cleaning.png
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import RAW, PROCESSED, REPORTS, FIGURES, FX_OUTLIER_RATIO, FX_MIN_OBS_PER_QUARTER
from utils import parse_dates, to_number, Log
import plot_style as ps

ps.setup(); P = ps.PALETTE; log = Log()
raw = pd.read_csv(RAW / "ugx_usd_daily.csv", dtype=str, keep_default_na=False)
log.note("read", "rows in the export", len(raw))
fx = pd.DataFrame({"date": parse_dates(raw.Date), "buy": to_number(raw.Buying), "sell": to_number(raw.Selling)})
assert fx.date.notna().all(), "unparsed dates"
log.note("dates", "rows in the second date layout (yyyy/mm/dd)", raw.Date.str.match(r"^\d{4}/").sum())

# 1. duplicates: the same date twice. Prove they are identical before dropping.
n = fx.duplicated("date").sum(); assert fx.duplicated().sum() == n, "duplicate dates with different values"
fx = fx.drop_duplicates("date").sort_values("date").reset_index(drop=True); log.note("dedupe", "duplicate date rows dropped", n)
# 2. weekends: Saturday rows only repeat Friday's rate
wk = fx.date.dt.weekday >= 5; log.note("weekends", "Saturday rows dropped (stale copies of Friday)", wk.sum()); fx = fx[~wk].reset_index(drop=True)
# 3. holidays: rows with no rate
blank = fx.buy.isna() | fx.sell.isna(); log.note("blanks", "bank-holiday rows with no rate dropped", blank.sum()); fx = fx[~blank].reset_index(drop=True)
# 4. inverted quotes: USD per UGX (about 0.00027) instead of UGX per USD; invert and swap buy/sell
inv = (fx.buy < 1) | (fx.sell < 1)
fx.loc[inv, ["buy", "sell"]] = np.column_stack([1 / fx.loc[inv, "sell"], 1 / fx.loc[inv, "buy"]])
log.note("units", "rows quoted as USD per UGX, inverted back to UGX per USD", inv.sum())
fx["mid"] = (fx.buy + fx.sell) / 2
# 5. keying errors: misplaced decimal (x10 or /10). Compare with the rolling median of neighbours.
med = fx.mid.rolling(21, center=True, min_periods=5).median()
ratio = fx.mid / med
bad = (ratio > FX_OUTLIER_RATIO) | (ratio < 1 / FX_OUTLIER_RATIO)
fx["flag_outlier_fixed"] = False
for i in fx.index[bad]:
    for f in (10, 0.1):
        if abs(fx.at[i, "mid"] / f / med[i] - 1) < 0.03:
            fx.loc[i, ["buy", "sell", "mid"]] = fx.loc[i, ["buy", "sell", "mid"]] / f; fx.at[i, "flag_outlier_fixed"] = True
assert fx.flag_outlier_fixed.sum() == bad.sum(), "an outlier could not be repaired by a decimal shift"
log.note("outliers", "rates with a misplaced decimal (x10 or /10), corrected", bad.sum())
assert fx.mid.between(3000, 4500).all(), "rate outside any plausible range"

# 6. gaps in the business-day calendar
bd = pd.bdate_range(fx.date.min(), fx.date.max()); missing = bd.difference(fx.date)
gaps = pd.Series(missing).diff().dt.days.gt(4).cumsum(); gaplen = pd.Series(missing).groupby(gaps.values).size()
log.note("gaps", "business days with no observation in total (holidays + export gaps)", len(missing))
log.note("gaps", "runs of 5+ consecutive missing business days (export gaps)", (gaplen >= 5).sum())
fx["quarter"] = fx.date.dt.to_period("Q").astype(str)
fx.to_csv(PROCESSED / "fx_daily_clean.csv", index=False)

# 7. quarterly average, end-of-quarter and coverage
g = fx.groupby("quarter")
q = pd.DataFrame({"usd_ugx_avg": g.mid.mean(), "usd_ugx_eop": g.mid.last(), "n_obs": g.size(),
                  "daily_vol_pct": g.mid.apply(lambda s: 100 * np.log(s).diff().std())}).reset_index()
assert (q.n_obs >= FX_MIN_OBS_PER_QUARTER).all(), "a quarter has too few observations for an average"
log.note("quarterly", "quarters built (minimum observations in a quarter: %d)" % q.n_obs.min(), len(q))
q.to_csv(PROCESSED / "fx_quarterly.csv", index=False); log.save(REPORTS / "cleaning_log_fx.csv")

fig, ax = plt.subplots(figsize=(9, 4.2))
ax.plot(fx.date, fx.mid, lw=.6, color=P["grey"], label="Daily mid-rate (cleaned)")
ax.step(pd.PeriodIndex(q.quarter, freq="Q").to_timestamp(how="start"), q.usd_ugx_avg, where="post", color=P["primary"], lw=2.2, label="Quarterly average")
ax.set_ylabel("UGX per USD"); ax.set_title("Cleaned exchange rate (daily and quarterly average)"); ax.legend(frameon=False)
fig.savefig(FIGURES / "01_fx_cleaning.png"); plt.close(fig)
