"""
Step 3 - Budget vs actual for 2025, then forecast revenue for January-June 2026.

Reads  : data/clean/accounts_monthly_clean.csv, data/clean/monthly_summary.csv
Writes : data/output/*.csv
Run:  python python/03_variance_and_forecast.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN, OUT = ROOT / "data" / "clean", ROOT / "data" / "output"
OUT.mkdir(exist_ok=True)
acc = pd.read_csv(CLEAN / "accounts_monthly_clean.csv", parse_dates=["month_start"])
summ = pd.read_csv(CLEAN / "monthly_summary.csv", parse_dates=["month_start"])
opex = acc[acc.section == "Operating expense"]

# ------------------------------------------------------------------ 1. budget vs actual, 2025, each cost line
# variance = actual - budget.  Positive = spent MORE than planned (bad for a cost).
def bva(df):
    g = df.groupby("line").agg(budget=("budget", "sum"), actual=("actual", "sum")).reset_index()
    g["variance"] = g.actual - g.budget
    g["variance_pct"] = (g.variance / g.budget * 100).round(1)
    return g
b25 = bva(opex[opex.year == 2025]).sort_values("variance_pct", ascending=False)
net_over = b25.variance.sum()
b25["share_of_net_overspend_pct"] = (b25.variance / net_over * 100).round(0)
b25["status"] = np.where(b25.variance_pct > 1.0, "Over budget", np.where(b25.variance_pct < -1.0, "Under budget", "On budget"))
tot = dict(line="TOTAL OPERATING COSTS", budget=b25.budget.sum(), actual=b25.actual.sum(), variance=net_over,
           variance_pct=round(net_over / b25.budget.sum() * 100, 1), share_of_net_overspend_pct=100, status="Over budget")
b25 = pd.concat([b25, pd.DataFrame([tot])], ignore_index=True)
b25.to_csv(OUT / "budget_vs_actual_2025.csv", index=False)

# the same table for every year, to see whether overspending is a habit
by_year = pd.concat([bva(opex[opex.year == y]).assign(year=y) for y in (2023, 2024, 2025)])
habit = by_year.pivot(index="line", columns="year", values="variance_pct").round(1)
habit.to_csv(OUT / "overspend_pct_by_year.csv")

# month by month, running total (cumulative) of cost actual vs budget in 2025
m25 = opex[opex.year == 2025].groupby("month_start").agg(budget=("budget", "sum"), actual=("actual", "sum")).reset_index()
m25["cumulative_budget"], m25["cumulative_actual"] = m25.budget.cumsum(), m25.actual.cumsum()
m25["cumulative_variance_pct"] = ((m25.cumulative_actual / m25.cumulative_budget - 1) * 100).round(2)
m25.to_csv(OUT / "opex_monthly_2025.csv", index=False)
line_month = opex[opex.year == 2025].assign(variance=lambda d: d.actual - d.budget)[["month_start", "line", "budget", "actual", "variance"]]
line_month.to_csv(OUT / "variance_by_line_and_month_2025.csv", index=False)

# ------------------------------------------------------------------ 2. yearly picture
y = summ.groupby("year").agg(revenue=("revenue", "sum"), cost_of_sales=("cost_of_sales", "sum"), operating_expenses=("operating_expenses", "sum"),
                              budget_revenue=("budget_revenue", "sum"), budget_opex=("budget_operating_expenses", "sum")).reset_index()
y["gross_profit"] = y.revenue - y.cost_of_sales
y["operating_profit"] = y.gross_profit - y.operating_expenses
y["gross_margin_pct"] = (y.gross_profit / y.revenue * 100).round(1)
y["operating_margin_pct"] = (y.operating_profit / y.revenue * 100).round(1)
y["revenue_growth_pct"] = (y.revenue.pct_change() * 100).round(1)
y["revenue_vs_budget_pct"] = ((y.revenue / y.budget_revenue - 1) * 100).round(1)
y["opex_vs_budget_pct"] = ((y.operating_expenses / y.budget_opex - 1) * 100).round(1)
y.to_csv(OUT / "yearly_summary.csv", index=False)

# ------------------------------------------------------------------ 3. FORECAST: linear trend x seasonal index
def fit(values, months):
    """values: monthly revenue in order; months: calendar month (1-12) of each value."""
    t = np.arange(len(values))
    slope, intercept = np.polyfit(t, values, 1)                     # straight-line trend
    ratio = values / (intercept + slope * t)                        # how far each month sits above/below the trend
    idx = pd.Series(ratio).groupby(np.asarray(months)).mean()       # average ratio per calendar month
    idx = idx / idx.mean()                                          # make the 12 indexes average exactly 1
    return slope, intercept, idx
def predict(slope, intercept, idx, t_new, months_new):
    return np.array([(intercept + slope * t) * idx[m] for t, m in zip(t_new, months_new)])

rev = summ.revenue.values; mon = summ.month.values
# 3a. backtest: pretend it is the end of June 2025 (30 months of data), forecast Jul-Dec 2025, compare with what happened
n_train = 30
sl, ic, idx_bt = fit(rev[:n_train], mon[:n_train])
t_test = np.arange(n_train, 36); m_test = mon[n_train:]; actual = rev[n_train:]
trend_only = ic + sl * t_test
methods = {
    "1 Naive (repeat June 2025)": np.repeat(rev[n_train - 1], 6),
    "2 Same month last year": rev[n_train - 12:36 - 12],
    "3 Straight-line trend only": trend_only,
    "4 Trend x seasonal index": predict(sl, ic, idx_bt, t_test, m_test),
}
rows, errs = [], {}
for name, f in methods.items():
    pe = (f - actual) / actual; errs[name] = pe
    rows.append(dict(method=name, MAE=round(np.abs(f - actual).mean()), MAPE_pct=round(np.abs(pe).mean() * 100, 1), bias_pct=round(pe.mean() * 100, 1)))
bt = pd.DataFrame(rows); bt.to_csv(OUT / "backtest_results.csv", index=False)
pd.DataFrame({"month_start": summ.month_start[n_train:].values, "actual": actual.round(0), **{k: v.round(0) for k, v in methods.items()}}).to_csv(OUT / "backtest_detail.csv", index=False)
best = bt.sort_values("MAPE_pct").iloc[0].method
sigma = errs["4 Trend x seasonal index"].std(ddof=1)

# 3b. final forecast: refit on all 36 months, project Jan-Jun 2026
slope, intercept, idx = fit(rev, mon)
t_new = np.arange(36, 42); m_new = np.arange(1, 7)
f26 = predict(slope, intercept, idx, t_new, m_new)
z = 1.28                                                           # about an 80% range
fc = pd.DataFrame({"month_start": pd.date_range("2026-01-01", periods=6, freq="MS"), "forecast": f26.round(0),
                   "low": (f26 * (1 - z * sigma)).round(0), "high": (f26 * (1 + z * sigma)).round(0),
                   "trend_value": (intercept + slope * t_new).round(0), "seasonal_index": [round(idx[m], 3) for m in m_new],
                   "same_month_2025": rev[24:30].round(0)})
fc["vs_same_month_2025_pct"] = ((fc.forecast / fc.same_month_2025 - 1) * 100).round(1)
fc.to_csv(OUT / "forecast_h1_2026.csv", index=False)
pd.DataFrame({"calendar_month": range(1, 13), "seasonal_index": idx.round(3).values}).to_csv(OUT / "seasonal_index.csv", index=False)

# one wide table for Tableau: actual, forecast and range as separate columns
wide = summ[["month_start", "revenue", "budget_revenue"]].rename(columns={"revenue": "actual"}).copy()
wide = pd.concat([wide, fc[["month_start", "forecast", "low", "high"]]], ignore_index=True)
wide["year"] = wide.month_start.dt.year
dec = wide.month_start == "2025-12-01"
wide.loc[dec, ["forecast", "low", "high"]] = wide.loc[dec, "actual"].values[0]          # joins the lines
wide.to_csv(OUT / "tableau_revenue_actual_vs_forecast.csv", index=False)

# ------------------------------------------------------------------ 4. KPIs
y25, y24 = y[y.year == 2025].iloc[0], y[y.year == 2024].iloc[0]
tm = b25[b25.line.isin(["Transport", "Marketing"])].variance.sum()
kpi = {
    "revenue_2025": y25.revenue, "revenue_2024": y24.revenue, "revenue_2023": y[y.year == 2023].iloc[0].revenue,
    "revenue_growth_2025_pct": y25.revenue_growth_pct, "revenue_vs_budget_2025_pct": y25.revenue_vs_budget_pct,
    "gross_margin_2025_pct": y25.gross_margin_pct, "operating_margin_2025_pct": y25.operating_margin_pct, "operating_profit_2025": y25.operating_profit,
    "opex_budget_2025": b25.iloc[-1].budget, "opex_actual_2025": b25.iloc[-1].actual, "opex_over_budget_pct": b25.iloc[-1].variance_pct,
    "net_overspend_2025": net_over, "transport_marketing_share_of_net_overspend_pct": round(tm / net_over * 100),
    "forecast_h1_2026": f26.sum().round(0), "h1_2025": rev[24:30].sum().round(0), "forecast_vs_h1_2025_pct": round((f26.sum() / rev[24:30].sum() - 1) * 100, 1),
    "forecast_lowest_month": fc.loc[fc.forecast.idxmin(), "month_start"].strftime("%B"),
    "trend_slope_per_month": round(slope), "trend_intercept": round(intercept),
    "backtest_best_method": best, "backtest_mape_pct": bt.set_index("method").loc[best, "MAPE_pct"], "backtest_sigma_pct": round(sigma * 100, 1),
    "estimated_months": int(summ.is_estimated.sum()),
}
pd.Series(kpi).rename("value").to_csv(OUT / "kpis.csv", header=True)
pd.set_option("display.width", 200)
print(pd.Series(kpi).to_string()); print(); print(b25.to_string(index=False)); print(); print(habit.to_string()); print(); print(y.to_string(index=False))
print(); print(bt.to_string(index=False)); print(); print(fc.to_string(index=False)); print(idx.round(3).to_string())
print(pd.read_csv(OUT / "backtest_detail.csv").to_string(index=False))
