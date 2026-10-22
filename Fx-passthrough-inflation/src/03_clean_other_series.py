"""Step 3 - clean the control series: Brent oil, US CPI, real GDP (fiscal quarters) and the policy rate.

Input : data/raw/brent_monthly.csv, us_cpi_monthly.csv, gdp_quarterly_fiscal.csv, policy_rate_decisions.csv
Output: data/processed/brent_quarterly.csv, us_cpi_quarterly.csv, gdp_quarterly.csv, policy_rate_quarterly.csv ; reports/cleaning_log_other.csv
"""
import numpy as np
import pandas as pd
from statsmodels.tsa.filters.hp_filter import hpfilter
from config import RAW, PROCESSED, REPORTS, HP_LAMBDA
from utils import parse_months, parse_dates, to_number, fiscal_to_calendar, Log

log = Log()


def monthly_to_quarterly(s: pd.Series, name: str) -> pd.DataFrame:
    s = s.sort_index(); first, last = s.first_valid_index(), s.last_valid_index()
    miss = s.loc[first:last].isna().sum(); s.loc[first:last] = s.loc[first:last].interpolate()
    log.note("interpolate", f"{name}: missing months filled by linear interpolation", miss)
    q = s.groupby(s.index.asfreq("Q")).agg(["mean", "size"]); assert (q["size"] == 3).all()
    return q["mean"].rename(name).rename_axis("quarter").reset_index().assign(quarter=lambda d: d.quarter.astype(str))


# --- Brent -------------------------------------------------------------------------------------------------
b = pd.read_csv(RAW / "brent_monthly.csv", dtype=str, keep_default_na=False)
log.note("brent", "placeholder cells ('..') set to missing", b.Brent_USD_bbl.eq("..").sum())
b = pd.DataFrame({"month": parse_months(b.Month), "brent_usd": to_number(b.Brent_USD_bbl)})
n = b.duplicated("month").sum(); b = b.drop_duplicates("month").set_index("month"); log.note("brent", "duplicate months dropped", n)
monthly_to_quarterly(b.brent_usd, "brent_usd").to_csv(PROCESSED / "brent_quarterly.csv", index=False)

# --- US CPI --------------------------------------------------------------------------------------------------------
u = pd.read_csv(RAW / "us_cpi_monthly.csv", dtype=str, keep_default_na=False)
log.note("us_cpi", "cells with '-' set to missing", u.CPI_U_1982_84_100.eq("-").sum())
u = pd.DataFrame({"month": parse_months(u.Month), "us_cpi": to_number(u.CPI_U_1982_84_100)}).set_index("month")
monthly_to_quarterly(u.us_cpi, "us_cpi").to_csv(PROCESSED / "us_cpi_quarterly.csv", index=False)

# --- GDP: fiscal quarters -> calendar quarters, latest vintage ----------------------------------------------------------
g = pd.read_csv(RAW / "gdp_quarterly_fiscal.csv", dtype=str, keep_default_na=False)
g["quarter"] = [str(fiscal_to_calendar(x.strip())) for x in g.Fiscal_quarter]
log.note("gdp", "fiscal-quarter labels (July-June year) converted to calendar quarters, three label styles", len(g))
g["gdp"] = to_number(g.Real_GDP_UGX_bn); g["rank"] = g.Vintage.map({"Revised": 0, "First release": 1})
n = g.duplicated("quarter").sum(); g = g.sort_values(["quarter", "rank"]).drop_duplicates("quarter").set_index("quarter")
log.note("gdp", "first-release rows dropped where a revised figure exists", n)
n_first = (g.Vintage == "First release").sum(); log.note("gdp", "recent quarters that only have a first release (kept)", n_first)
g["ln_gdp"] = np.log(g.gdp)
cycle, trend = hpfilter(g.ln_gdp, lamb=HP_LAMBDA)
g["output_gap_pct"] = 100 * cycle; g["gdp_trend"] = np.exp(trend)
g[["gdp", "output_gap_pct", "gdp_trend"]].rename(columns={"gdp": "real_gdp"}).reset_index().to_csv(PROCESSED / "gdp_quarterly.csv", index=False)
log.note("gdp", "quarters with an HP-filter output gap (lambda=1600)", len(g))

# --- policy rate: step function -> time-weighted quarterly average ---------------------------------------------------------------
p = pd.read_csv(RAW / "policy_rate_decisions.csv", dtype=str, keep_default_na=False)
p = pd.DataFrame({"date": parse_dates(p.Decision_date), "cbr": p.CBR.str.replace("%", "", regex=False).astype(float)})
assert p.date.notna().all()
n = p.duplicated().sum(); p = p.drop_duplicates().sort_values("date"); log.note("policy", "duplicate decisions dropped", n)
days = pd.date_range(p.date.min(), "2025-12-31", freq="D")
daily = p.set_index("date").cbr.reindex(days).ffill()
pq = daily.groupby(daily.index.to_period("Q")).mean()
out = pq.rename("policy_rate").rename_axis("quarter").reset_index(); out["quarter"] = out.quarter.astype(str)
out["d_policy_rate"] = out.policy_rate.diff()
out.to_csv(PROCESSED / "policy_rate_quarterly.csv", index=False)
log.note("policy", "decisions turned into a daily step function and averaged by quarter", len(p)); log.save(REPORTS / "cleaning_log_other.csv")
