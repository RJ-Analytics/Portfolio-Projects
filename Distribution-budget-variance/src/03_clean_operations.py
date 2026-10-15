"""Step 3 - clean the operational feeds (sales system, fleet log) and reconcile revenue to the ledger.

Input : data/raw/sales_system_monthly.csv, fleet_log_monthly.csv, data/processed/gl_pnl.csv
Output: data/processed/drivers_actual.csv   (period, depot_id, driver, qty, imputed)
        reports/tables/revenue_reconciliation.csv
        reports/cleaning_log_operations.csv
"""
import numpy as np
import pandas as pd
from config import RAW, PROCESSED, REPORTS, TABLES, CATEGORIES, RECON_TOLERANCE
from utils import to_number, depot_id

log = []


def note(step, detail, n):
    log.append({"step": step, "detail": detail, "rows_affected": int(n)})
    print(f"[{step}] {detail}: {int(n):,}")


gl = pd.read_csv(PROCESSED / "gl_pnl.csv", parse_dates=["posting_date"])
rev = gl[gl.report_section == "Revenue"]

# --- sales system ---------------------------------------------------------------------------------------
ss = pd.read_csv(RAW / "sales_system_monthly.csv", dtype=str, keep_default_na=False)
CAT = {"beverages": "BEV", "bev": "BEV", "packaged foods": "FDS", "foods": "FDS", "household care": "HHC", "household": "HHC",
       "personal care": "PCR", "pers. care": "PCR", "stationery & other": "STA", "stationery": "STA"}
raw_labels = ss.category.nunique()
ss["category"] = ss.category.str.strip().str.lower().map(CAT)
assert ss.category.notna().all()
note("labels", f"category labels collapsed to {len(CATEGORIES)} codes (from {raw_labels} spellings)", raw_labels)
ss = pd.DataFrame({"period": ss.month.str.strip(), "depot_id": depot_id(ss.branch), "category": ss.category,
                   "cases": to_number(ss.cases_sold), "net_sales": to_number(ss.net_sales_ugx)})
n_dup = ss.duplicated(["period", "depot_id", "category"]).sum()
assert ss.duplicated().sum() == n_dup, "duplicate keys carry different values"
ss = ss.drop_duplicates(["period", "depot_id", "category"])
note("dedupe", "duplicate depot-month-category rows dropped", n_dup)

# --- reconcile sales system with the ledger (revenue by depot-month) ----------------------------------------
glm = rev.groupby(["period", "depot_id"]).pnl_amount_ugx.sum().rename("gl_revenue")
raw_period = rev.assign(raw_period=rev.posting_date.dt.strftime("%Y-%m")).groupby(["raw_period", "depot_id"]).pnl_amount_ugx.sum()
raw_period.index.names = ["period", "depot_id"]
sm = ss.groupby(["period", "depot_id"]).net_sales.sum().rename("sales_system")
rec = pd.concat([glm, raw_period.rename("gl_by_posting_month"), sm], axis=1).reset_index()
rec["diff_pct_after_fix"] = (rec.gl_revenue - rec.sales_system) / rec.sales_system
rec["diff_pct_by_posting_month"] = (rec.gl_by_posting_month - rec.sales_system) / rec.sales_system
rec["status"] = np.where(rec.sales_system.isna(), "missing in sales system",
                 np.where(rec.diff_pct_after_fix.abs() > RECON_TOLERANCE, "OUT", "ok"))
rec.to_csv(TABLES / "revenue_reconciliation.csv", index=False)
note("recon", "depot-months out by more than 0.5% if the ledger is read by posting month (before the cut-off fix)",
     (rec.diff_pct_by_posting_month.abs() > RECON_TOLERANCE).sum())
note("recon", "depot-months out by more than 0.5% after the cut-off fix", (rec.status == "OUT").sum())
note("recon", "depot-months missing from the sales system export", (rec.status == "missing in sales system").sum())

# --- fill the missing depot-month from the ledger ----------------------------------------------------------------
full = pd.MultiIndex.from_product([sorted(rev.period.unique()), sorted(rev.depot_id.unique()), list(CATEGORIES)],
                                  names=["period", "depot_id", "category"]).to_frame(index=False)
ss = full.merge(ss, how="left", on=["period", "depot_id", "category"])
ss["imputed"] = ss.cases.isna()
glc = rev.groupby(["period", "depot_id", "budget_line_id"]).pnl_amount_ugx.sum().reset_index()
glc["category"] = glc.budget_line_id.str[-3:]
ss = ss.merge(glc[["period", "depot_id", "category", "pnl_amount_ugx"]], how="left", on=["period", "depot_id", "category"])
ss["price"] = ss.net_sales / ss.cases
for idx in ss.index[ss.imputed]:
    r = ss.loc[idx]
    p = pd.Period(r.period, "M")
    nb = ss[(ss.depot_id == r.depot_id) & (ss.category == r.category) & ss.period.isin([str(p - 1), str(p + 1)]) & ~ss.imputed]
    ss.loc[idx, "net_sales"] = r.pnl_amount_ugx
    ss.loc[idx, "cases"] = round(r.pnl_amount_ugx / nb.price.mean())
note("impute", "depot-month-category rows rebuilt from ledger revenue / neighbouring-month price per case", ss.imputed.sum())
cat_long = ss.assign(driver="cases_" + ss.category)[["period", "depot_id", "driver", "cases", "imputed"]].rename(columns={"cases": "qty"})
tot = ss.groupby(["period", "depot_id"], as_index=False).agg(qty=("cases", "sum"), imputed=("imputed", "max")).assign(driver="cases_sold")
sales = rev.groupby(["period", "depot_id"], as_index=False).pnl_amount_ugx.sum().rename(columns={"pnl_amount_ugx": "qty"}).assign(driver="net_sales_ugx", imputed=False)

# --- fleet log ------------------------------------------------------------------------------------------------------------
fl = pd.read_csv(RAW / "fleet_log_monthly.csv", dtype=str, keep_default_na=False)
fl = pd.DataFrame({"period": fl.month.str.strip(), "depot_id": depot_id(fl.depot), "km": to_number(fl.delivery_km),
                   "litres": to_number(fl.fuel_litres)})
n = fl.duplicated(["period", "depot_id"]).sum()
fl = fl.drop_duplicates(["period", "depot_id"])
note("dedupe", "duplicate fleet-log rows dropped", n)
fl["imputed"] = fl.km.isna()
fl["yr"] = fl.period.str[:4]
kpl = fl.groupby(["depot_id", "yr"]).apply(lambda g: g.km.sum() / g.loc[g.km.notna(), "litres"].sum(), include_groups=False)
for idx in fl.index[fl.imputed]:
    fl.loc[idx, "km"] = round(fl.loc[idx, "litres"] * kpl[(fl.loc[idx, "depot_id"], fl.loc[idx, "yr"])])
note("impute", "blank delivery_km filled from litres x that depot's km-per-litre for the year", fl.imputed.sum())
fuel = fl.assign(driver="fuel_litres", qty=fl.litres)[["period", "depot_id", "driver", "qty", "imputed"]]
km = fl.assign(driver="delivery_km", qty=fl.km)[["period", "depot_id", "driver", "qty", "imputed"]]

drivers = pd.concat([cat_long, tot, sales, fuel, km], ignore_index=True)
drivers.to_csv(PROCESSED / "drivers_actual.csv", index=False)
note("output", "actual driver rows written", len(drivers))
pd.DataFrame(log).to_csv(REPORTS / "cleaning_log_operations.csv", index=False)
