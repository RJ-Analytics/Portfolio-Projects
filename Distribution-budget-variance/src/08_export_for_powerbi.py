"""Step 8 - write a small star schema for Power BI (powerbi/exports/) plus a theme file.

Tables (all PII-free, simulated):
  fact_pnl_monthly      grain: month x depot x budget line   (budget, actual, variance, volume / price / timing split)
  fact_drivers          grain: month x depot x driver         (budget and actual quantities)
  fact_exceptions       grain: month x budget line            (lines that breach the exception rule)
  fact_forecast_backtest, fact_forecast_by_line
  fact_gl_lines         grain: ledger line (P&L accounts only) - for drill-through to the journal
  dim_date, dim_budget_line, dim_depot
"""
import json
import pandas as pd
from config import RAW, PROCESSED, TABLES, POWERBI, FOCUS_YEAR

v = pd.read_csv(PROCESSED / "variance_monthly.csv")
lines = pd.read_csv(RAW / "budget_lines.csv")
key = lambda s: pd.to_datetime(s + "-01").dt.strftime("%Y-%m-%d")

f = v[["period", "depot_id", "budget_line_id", "budget_ugx", "actual_ugx", "variance_ugx", "profit_impact_ugx",
       "volume_ugx", "price_ugx", "timing_ugx"]].copy()
f.insert(0, "month_start", key(f.period)); f = f.drop(columns="period")
f.round(2).to_csv(POWERBI / "fact_pnl_monthly.csv", index=False)

da = pd.read_csv(PROCESSED / "drivers_actual.csv").rename(columns={"qty": "actual_qty"})[["period", "depot_id", "driver", "actual_qty", "imputed"]]
db = pd.read_csv(PROCESSED / "drivers_budget.csv").rename(columns={"qty": "budget_qty"})
d = db.merge(da, how="outer", on=["period", "depot_id", "driver"])
d.insert(0, "month_start", key(d.period)); d = d.drop(columns="period")
d.round(2).to_csv(POWERBI / "fact_drivers.csv", index=False)

ex = pd.read_csv(TABLES / "exception_list.csv")
ex.insert(0, "month_start", key(ex.period)); ex.drop(columns="period").round(4).to_csv(POWERBI / "fact_exceptions.csv", index=False)
pd.read_csv(TABLES / "forecast_backtest.csv").round(5).to_csv(POWERBI / "fact_forecast_backtest.csv", index=False)
pd.read_csv(TABLES / "forecast_by_line_cutoff_sep.csv").round(2).to_csv(POWERBI / "fact_forecast_by_line.csv", index=False)

gl = pd.read_csv(PROCESSED / "gl_pnl.csv")
g = gl[["journal_id", "line_no", "posting_date", "period", "depot_id", "budget_line_id", "account_code", "narration", "counterparty",
        "pnl_amount_ugx", "reclass_method", "depot_method", "flag_period_shift"]].copy()
g.insert(3, "month_start", key(g.period)); g.drop(columns="period").to_csv(POWERBI / "fact_gl_lines.csv", index=False)

months = pd.date_range("2024-01-01", "2025-12-01", freq="MS")
dd = pd.DataFrame({"month_start": months.strftime("%Y-%m-%d"), "year": months.year, "quarter_no": months.quarter,
                   "quarter_label": [f"{m.year} Q{m.quarter}" for m in months], "month_no": months.month,
                   "month_name": months.strftime("%B"), "month_short": months.strftime("%b"),
                   "year_month": months.strftime("%Y-%m"), "is_focus_year": months.year == FOCUS_YEAR})
dd.to_csv(POWERBI / "dim_date.csv", index=False)
order = {"Revenue": 1, "Cost of sales": 2, "Operating expense": 3}
dl = lines.copy(); dl["sort_order"] = range(1, len(dl) + 1); dl["section_order"] = dl.section.map(order)
dl["profit_sign"] = dl.section.map({"Revenue": 1, "Cost of sales": -1, "Operating expense": -1})
dl.to_csv(POWERBI / "dim_budget_line.csv", index=False)
dp = pd.read_csv(RAW / "depots.csv")
dp.loc[len(dp)] = ["UNA", "Unallocated (no depot on ledger line)", "n/a"]      # only appears in fact_gl_lines
dp.to_csv(POWERBI / "dim_depot.csv", index=False)

theme = {"name": "Budget variance", "dataColors": ["#0F4C5C", "#E36414", "#C9A227", "#2E8B57", "#8C8C8C", "#C0392B", "#5F9EA0", "#7A4E2D"],
         "background": "#FFFFFF", "foreground": "#1F2933", "tableAccent": "#0F4C5C",
         "good": "#2E8B57", "bad": "#C0392B", "neutral": "#C9A227",
         "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 14, "color": "#0F4C5C"},
                         "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": "#1F2933"}}}
json.dump(theme, open(POWERBI.parent / "theme.json", "w"), indent=2)
for p in sorted(POWERBI.glob("*.csv")):
    print(f"{p.name:32s} {len(pd.read_csv(p)):>7,} rows  {p.stat().st_size / 1e6:5.2f} MB")
