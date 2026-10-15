"""Step 9 - write MySQL-loadable CSVs (NULL as \\N) into data/sql_ready/ for sql/01_schema_and_load.sql."""
import pandas as pd
from config import RAW, PROCESSED, SQL_READY

nz = lambda df: df.where(df.notna(), None)
def out(name, df):
    df.to_csv(SQL_READY / f"{name}.csv", index=False, na_rep="\\N"); print(f"{name:18s}{len(df):>8,} rows")

out("depots", pd.read_csv(RAW / "depots.csv"))
out("budget_lines", pd.read_csv(RAW / "budget_lines.csv"))
out("accounts", pd.read_csv(RAW / "chart_of_accounts.csv"))
gl = pd.read_csv(PROCESSED / "gl_clean.csv")
gl["flag_missing_contra"] = gl.flag_missing_contra.astype(int); gl["flag_period_shift"] = gl.flag_period_shift.astype(int)
gl["posting_date"] = gl.posting_date.str[:10]
out("gl_lines", gl[["journal_id", "line_no", "posting_date", "period", "fiscal_year", "journal_type", "account_code", "report_section",
                   "budget_line_id", "depot_id", "narration", "debit_ugx", "credit_ugx", "pnl_amount_ugx", "flag_missing_contra",
                   "flag_period_shift", "reclass_method", "depot_method"]])
out("budget_monthly", pd.read_csv(PROCESSED / "budget_clean.csv"))
da = pd.read_csv(PROCESSED / "drivers_actual.csv").rename(columns={"qty": "actual_qty"})[["period", "depot_id", "driver", "actual_qty"]]
db = pd.read_csv(PROCESSED / "drivers_budget.csv").rename(columns={"qty": "budget_qty"})
out("drivers", db.merge(da, how="outer", on=["period", "depot_id", "driver"]))
