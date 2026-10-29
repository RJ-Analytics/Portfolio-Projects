"""
Step 3 - Analyse the clean data and forecast sales for Jan-Jun 2026.

Reads  : data/clean/*.csv
Writes : data/output/*.csv   (monthly sales, category summary, backtest, forecast, KPIs ...)

The forecast is deliberately simple so I can explain and rebuild it in Excel:
    forecast for a month = same month last year x growth rate
I test it against three even simpler methods on months it has not seen (a backtest).
Run:  python python/03_analysis_and_forecast.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN, OUT = ROOT / "data" / "clean", ROOT / "data" / "output"
OUT.mkdir(parents=True, exist_ok=True)

orders = pd.read_csv(CLEAN / "orders_clean.csv", parse_dates=["order_date", "month_start"])
promos = pd.read_csv(CLEAN / "promotions_clean.csv", parse_dates=["start_date", "end_date"])
customers = pd.read_csv(CLEAN / "customers_clean.csv")
sales = orders[orders.is_sale].copy()                     # only Completed orders count as sales
s25 = sales[sales.year == 2025]

# ---------------------------------------------------------------- 1. monthly sales
monthly = (sales.groupby("month_start")
           .agg(orders=("order_id", "count"), sales=("total_amount", "sum"), units=("quantity", "sum"))
           .reset_index())
monthly["sales"] = monthly.sales.round(2)
monthly["avg_order_value"] = (monthly.sales / monthly.orders).round(2)
monthly["year"], monthly["month"] = monthly.month_start.dt.year, monthly.month_start.dt.month
prev = monthly.set_index(["year", "month"]).sales
monthly["sales_last_year"] = [prev.get((y - 1, m), np.nan) for y, m in zip(monthly.year, monthly.month)]
monthly["yoy_growth_pct"] = ((monthly.sales / monthly.sales_last_year - 1) * 100).round(1)
monthly.to_csv(OUT / "monthly_sales.csv", index=False)

# ---------------------------------------------------------------- 2. category, product, weekday, payment
cat = s25.groupby("category").agg(sales=("total_amount", "sum"), orders=("order_id", "count")).reset_index()
cat["share_pct"] = (cat.sales / cat.sales.sum() * 100).round(1)
cat = cat.sort_values("sales", ascending=False)
cat["cumulative_share_pct"] = (cat.sales.cumsum() / cat.sales.sum() * 100).round(1)
cat.round(2).to_csv(OUT / "category_summary_2025.csv", index=False)

cm = s25.groupby(["month_start", "category"]).total_amount.sum().round(2).reset_index()
cm.to_csv(OUT / "category_by_month_2025.csv", index=False)

top = (s25.groupby(["product_code", "product_name", "category"]).agg(sales=("total_amount", "sum"), units=("quantity", "sum"))
       .reset_index().sort_values("sales", ascending=False))
top["share_pct"] = (top.sales / top.sales.sum() * 100).round(2)
top["cumulative_share_pct"] = (top.sales.cumsum() / top.sales.sum() * 100).round(1)
top["abc_class"] = np.where(top.cumulative_share_pct <= 80, "A", np.where(top.cumulative_share_pct <= 95, "B", "C"))
top.round(2).to_csv(OUT / "product_ranking_2025.csv", index=False)

dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
daily = s25.groupby("order_date").total_amount.sum().reset_index()
daily["day_of_week"] = daily.order_date.dt.day_name()
dow = daily.groupby("day_of_week").total_amount.mean().reindex(dow_order).round(0).reset_index(name="avg_daily_sales")
dow.to_csv(OUT / "sales_by_weekday_2025.csv", index=False)

pay = s25.groupby("payment_method").total_amount.sum().reset_index()
pay["share_pct"] = (pay.total_amount / pay.total_amount.sum() * 100).round(1)
pay.to_csv(OUT / "payment_mix_2025.csv", index=False)

# ---------------------------------------------------------------- 3. promotion effect
# A day counts as a "promo day" if it falls inside any promotion window in promotions.csv.
all_days = pd.date_range("2025-01-01", "2025-12-31")
promo_day = pd.Series(False, index=all_days)
for _, r in promos[promos.start_date.dt.year == 2025].iterrows():
    promo_day[(all_days >= r.start_date) & (all_days <= r.end_date)] = True
d = pd.DataFrame({"order_date": all_days, "is_promo_day": promo_day.values})
d = d.merge(daily[["order_date", "total_amount"]], on="order_date", how="left").fillna({"total_amount": 0})
d["month"] = d.order_date.dt.month
# compare promo days with normal days in the SAME month, so the Nov/Dec rise doesn't fake an effect
pm = d.groupby(["month", "is_promo_day"]).total_amount.mean().unstack()
pm = pm.dropna()
pm["uplift_pct"] = ((pm[True] / pm[False] - 1) * 100).round(1)
pm.columns = ["avg_daily_normal", "avg_daily_promo", "uplift_pct"]
pm = pm.round(0).assign(uplift_pct=pm.uplift_pct).reset_index()
promo_uplift_overall = round(pm.uplift_pct.median(), 1)      # median, because one short weekend promo (June) is an outlier
pm.to_csv(OUT / "promo_uplift_2025.csv", index=False)

# ---------------------------------------------------------------- 4. FORECAST
ms = monthly.set_index("month_start").sales
y24 = ms["2024-01-01":"2024-12-01"].values
y25 = ms["2025-01-01":"2025-12-01"].values

# 4a. Backtest: pretend it is end of June 2025, forecast Jul-Dec 2025, compare with what really happened
train_end = 6
actual = y25[train_end:]
growth_train = y25[:train_end].sum() / y24[:train_end].sum()
methods = {
    "1 Naive (repeat June)":                  np.repeat(y25[train_end - 1], 6),
    "2 3-month moving average":               np.repeat(y25[train_end - 3:train_end].mean(), 6),
    "3 Same month last year":                 y24[train_end:],
    "4 Same month last year x growth":        y24[train_end:] * growth_train,
}
rows, errs = [], {}
for name, f in methods.items():
    pe = (f - actual) / actual
    errs[name] = pe
    rows.append(dict(method=name, MAE=round(np.abs(f - actual).mean(), 0), MAPE_pct=round(np.abs(pe).mean() * 100, 1),
                     bias_pct=round(pe.mean() * 100, 1)))
bt = pd.DataFrame(rows)
bt.to_csv(OUT / "backtest_results.csv", index=False)
best = bt.sort_values("MAPE_pct").iloc[0].method
bt_detail = pd.DataFrame({"month": pd.date_range("2025-07-01", periods=6, freq="MS"), "actual": actual.round(0),
                          **{k: v.round(0) for k, v in methods.items()}})
bt_detail.to_csv(OUT / "backtest_detail.csv", index=False)

# 4b. Final forecast using all 24 months
growth_full = y25.sum() / y24.sum()
f26 = y25[:6] * growth_full                                   # Jan-Jun 2026
sigma = errs[best].std(ddof=1)                                # spread of % errors in the backtest
z = 1.28                                                      # roughly an 80% range
fc = pd.DataFrame({"month_start": pd.date_range("2026-01-01", periods=6, freq="MS"),
                   "forecast": f26.round(0), "low": (f26 * (1 - z * sigma)).round(0), "high": (f26 * (1 + z * sigma)).round(0)})
# cautious scenario: the backtest over-forecast, so also show growth measured on the latest six months only
growth_h2 = y25[6:].sum() / y24[6:].sum()
fc["cautious_forecast"] = (y25[:6] * growth_h2).round(0)
fc["cautious_growth_pct"] = round((growth_h2 - 1) * 100, 1)
fc["same_month_2025"] = y25[:6].round(0)
fc["growth_applied_pct"] = round((growth_full - 1) * 100, 1)
fc.to_csv(OUT / "forecast_h1_2026.csv", index=False)


# ---------------------------------------------------------------- 5. KPIs and extra checks
cust_orders = s25[s25.customer_id != "WALK-IN"].groupby("customer_id").size()
status25 = orders[orders.year == 2025].status.value_counts(normalize=True) * 100
kpi = {
    "sales_2025": round(s25.total_amount.sum(), 0), "orders_2025": len(s25),
    "avg_order_value_2025": round(s25.total_amount.mean(), 1),
    "sales_2024": round(sales[sales.year == 2024].total_amount.sum(), 0),
    "yoy_growth_pct": round((growth_full - 1) * 100, 1),
    "top2_category_share_pct": round(cat.share_pct.head(2).sum(), 1),
    "nov_dec_share_pct": round(s25[s25.month.isin([11, 12])].total_amount.sum() / s25.total_amount.sum() * 100, 1),
    "peak_month": monthly[monthly.year == 2025].sort_values("sales").iloc[-1].month_start.strftime("%B"),
    "lowest_month": monthly[monthly.year == 2025].sort_values("sales").iloc[0].month_start.strftime("%B"),
    "fri_sat_vs_other_days_pct": round((dow.set_index("day_of_week").avg_daily_sales[["Friday", "Saturday"]].mean() /
                                       dow.set_index("day_of_week").avg_daily_sales.drop(["Friday", "Saturday"]).mean() - 1) * 100, 1),
    "promo_uplift_pct": promo_uplift_overall,
    "walk_in_share_of_orders_pct": round((s25.customer_id == "WALK-IN").mean() * 100, 1),
    "repeat_customers_pct": round((cust_orders >= 2).mean() * 100, 1),
    "cancelled_pct_2025": round(status25.get("Cancelled", 0), 1), "returned_pct_2025": round(status25.get("Returned", 0), 1),
    "forecast_h1_2026": round(f26.sum(), 0), "h1_2025": round(y25[:6].sum(), 0),
    "forecast_growth_used_pct": round((growth_full - 1) * 100, 1), "cautious_growth_pct": round((growth_h2 - 1) * 100, 1),
    "forecast_h1_2026_cautious": round((y25[:6] * growth_h2).sum(), 0), "h1_yoy_growth_pct": round((growth_train - 1) * 100, 1), "backtest_best_method": best,
    "backtest_best_mape_pct": float(bt.sort_values("MAPE_pct").iloc[0].MAPE_pct), "backtest_sigma_pct": round(sigma * 100, 1),
    "a_class_products": int((top.abc_class == "A").sum()), "total_products": len(top),
    "estimated_rows_2025": int(s25.estimated_row.sum()),
}
pd.Series(kpi).rename("value").to_csv(OUT / "kpis.csv", header=True)
print(pd.Series(kpi).to_string()); print(); print(bt.to_string(index=False)); print(); print(fc.to_string(index=False))
print(); print(cat.to_string(index=False)); print(); print(pm.to_string(index=False)); print(dow.to_string(index=False)); print(top.head(8).to_string(index=False))
print(monthly[monthly.year==2025][["month_start","orders","sales","yoy_growth_pct"]].to_string(index=False))
