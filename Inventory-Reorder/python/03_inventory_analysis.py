"""
Step 3 - Work out stock position, days of cover, reorder levels, ABC class, overstock and shrinkage.

Reads  : data/clean/*.csv
Writes : data/output/*.csv
These are the same calculations as sql/03_analysis_queries.sql. I run both and compare the answers.

Settings (change them here to see the answer move):
  WINDOW         days of recent sales used for "average daily sales"
  MIN_DAYS       reorder level: a product below this many days of cover needs ordering
  OVERSTOCK_DAYS above this many days of cover a product is holding more than it needs
  TARGET_DAYS    when ordering, bring stock up to this many days of cover
  Z              safety factor for about 95% service level (used for the lead-time reorder point)
Run:  python python/03_inventory_analysis.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

AS_OF, WINDOW, MIN_DAYS, OVERSTOCK_DAYS, TARGET_DAYS, Z = pd.Timestamp("2025-12-31"), 90, 14, 35, 21, 1.65
ROOT = Path(__file__).resolve().parent.parent
CLEAN, OUT = ROOT / "data" / "clean", ROOT / "data" / "output"
OUT.mkdir(parents=True, exist_ok=True)

prod = pd.read_csv(CLEAN / "products_clean.csv")
sup = pd.read_csv(CLEAN / "suppliers_clean.csv")
mv = pd.read_csv(CLEAN / "stock_movements_clean.csv", parse_dates=["movement_date"])
prod = prod.merge(sup[["supplier_id", "supplier_name", "lead_time_days"]], on="supplier_id")

# ---------------------------------------------------------------- 1. stock position for every product
stock = mv.groupby("product_code").qty_units.sum().rename("current_stock")
start = AS_OF - pd.Timedelta(days=WINDOW - 1)                                  # 3 Oct 2025 ... 31 Dec 2025 = 90 days
sales = mv[(mv.movement_type == "Sale")]
daily = (-sales[sales.movement_date >= start].groupby(["product_code", "movement_date"]).qty_units.sum()).unstack(fill_value=0)
daily = daily.reindex(columns=pd.date_range(start, AS_OF), fill_value=0).reindex(prod.product_code, fill_value=0)
pos = prod.set_index("product_code").join(stock)
pos["units_sold_90d"] = daily.sum(axis=1)
pos["avg_daily_sales"] = pos.units_sold_90d / WINDOW
pos["std_daily_sales"] = daily.std(axis=1, ddof=1)
pos["days_of_cover"] = np.floor(pos.current_stock / pos.avg_daily_sales.replace(0, np.nan) * 10 + 0.5) / 10      # round half up, like Excel and MySQL
pos["safety_stock"] = np.ceil(Z * pos.std_daily_sales * np.sqrt(pos.lead_time_days))
pos["reorder_point"] = np.ceil(pos.avg_daily_sales * pos.lead_time_days + pos.safety_stock)
pos["stock_value"] = pos.current_stock * pos.unit_cost
pos["below_reorder_point"] = (pos.current_stock <= pos.reorder_point) & (pos.avg_daily_sales > 0)

def status(r):
    if r.avg_daily_sales == 0: return "No recent sales"
    if r.days_of_cover < MIN_DAYS: return "Below minimum"
    if r.days_of_cover > OVERSTOCK_DAYS: return "Overstocked"
    return "OK"
pos["status"] = pos.apply(status, axis=1)
pos["stockout_before_delivery"] = (pos.days_of_cover < pos.lead_time_days) & (pos.status == "Below minimum")
pos["projected_stockout_date"] = np.where(pos.avg_daily_sales > 0, (AS_OF + pd.to_timedelta(np.floor(pos.days_of_cover.fillna(0)), unit="D")).dt.strftime("%Y-%m-%d"), "")

# annual sales and ABC class (by sales value at list price)
yr = (-sales.groupby("product_code").qty_units.sum()).reindex(pos.index).fillna(0)
pos["units_sold_2025"] = yr; pos["sales_value_2025"] = yr * pos.unit_price
rank = pos.sort_values("sales_value_2025", ascending=False)
cum = rank.sales_value_2025.cumsum() / rank.sales_value_2025.sum() * 100
pos["cumulative_share_pct"] = cum.reindex(pos.index).round(1)
pos["abc_class"] = np.where(pos.cumulative_share_pct <= 80, "A", np.where(pos.cumulative_share_pct <= 95, "B", "C"))

# what to order (only for products below the minimum): enough to reach TARGET_DAYS of cover, in whole cartons.
# For short-life products the target is capped at 80% of shelf life so I never order more than can be sold before it expires.
shelf = pos.index.to_series().map(prod.set_index("product_code").shelf_life_days)
target_days = np.minimum(TARGET_DAYS, 0.8 * shelf)
need = (target_days * pos.avg_daily_sales - pos.current_stock).clip(lower=0)
pos["suggested_order_units"] = np.where(pos.status == "Below minimum", np.ceil(need / pos.pack_size) * pos.pack_size, 0).astype(int)
pos["suggested_order_cost"] = pos.suggested_order_units * pos.unit_cost
# stock above OVERSTOCK_DAYS of cover is "excess"
excess_u = (pos.current_stock - OVERSTOCK_DAYS * pos.avg_daily_sales).clip(lower=0)
pos["excess_units"] = np.where(pos.status == "Overstocked", np.floor(excess_u), 0).astype(int)
pos["excess_value"] = pos.excess_units * pos.unit_cost
pos = pos.reset_index()
cols = ["product_code", "product_name", "category", "supplier_name", "lead_time_days", "pack_size", "unit_cost", "unit_price",
        "current_stock", "units_sold_90d", "avg_daily_sales", "std_daily_sales", "days_of_cover", "status", "safety_stock", "reorder_point",
        "below_reorder_point", "stockout_before_delivery", "projected_stockout_date", "stock_value", "units_sold_2025", "sales_value_2025",
        "cumulative_share_pct", "abc_class", "suggested_order_units", "suggested_order_cost", "excess_units", "excess_value"]
pos = pos[cols]
pos.round(6).to_csv(OUT / "stock_position.csv", index=False)

# ---------------------------------------------------------------- 2. by category (cover = total stock / total daily sales)
cat = pos.groupby("category").agg(products=("product_code", "count"), stock_units=("current_stock", "sum"), avg_daily_sales=("avg_daily_sales", "sum"),
                                  stock_value=("stock_value", "sum"), below_minimum=("status", lambda s: (s == "Below minimum").sum()),
                                  overstocked=("status", lambda s: (s == "Overstocked").sum()), excess_value=("excess_value", "sum")).reset_index()
cat["days_of_cover"] = (cat.stock_units / cat.avg_daily_sales).round(1)
cat = cat.sort_values("days_of_cover")
cat.round(1).to_csv(OUT / "category_cover.csv", index=False)

below = pos[pos.status == "Below minimum"].sort_values("days_of_cover")
below.to_csv(OUT / "below_minimum_products.csv", index=False)
over = pos[pos.status == "Overstocked"].sort_values("excess_value", ascending=False)
over.to_csv(OUT / "overstock_products.csv", index=False)

# ---------------------------------------------------------------- 3. month-end stock value, turnover
mv["month_start"] = mv.movement_date.dt.to_period("M").dt.to_timestamp()
net = mv.groupby(["product_code", "month_start"]).qty_units.sum().unstack(fill_value=0)
net = net.reindex(prod.product_code, fill_value=0)
month_end_units = net.cumsum(axis=1)
cost = prod.set_index("product_code").unit_cost
me_val = month_end_units.mul(cost, axis=0).sum()
flows = mv.groupby(["month_start", "movement_type"]).qty_units.sum().unstack(fill_value=0)
cogs_m = (-sales.assign(v=sales.qty_units * sales.product_code.map(cost)).groupby("month_start" if "month_start" in sales else sales.movement_date.dt.to_period("M").dt.to_timestamp()).v.sum())
monthly = pd.DataFrame({"month_start": me_val.index, "stock_value_month_end": me_val.values.round(0),
                        "units_received": flows.Receipt.reindex(me_val.index).values, "units_sold": (-flows.Sale.reindex(me_val.index)).values,
                        "cogs": cogs_m.reindex(me_val.index).values.round(0)})
monthly.to_csv(OUT / "monthly_stock.csv", index=False)
cogs_year = monthly.cogs.sum(); avg_inv = monthly.stock_value_month_end.mean()
turnover = cogs_year / avg_inv

# ---------------------------------------------------------------- 4. shrinkage (write-offs)
adj = mv[(mv.movement_type == "Adjustment") & (mv.qty_units < 0)].merge(prod[["product_code", "category", "unit_cost"]], on="product_code", suffixes=("_mv", ""))
adj["loss_value"] = -adj.qty_units * adj.unit_cost
shr = adj.groupby(["category", "reason"]).agg(units=("qty_units", lambda s: -s.sum()), loss_value=("loss_value", "sum")).reset_index()
shr.round(0).to_csv(OUT / "shrinkage_by_category_reason.csv", index=False)
shr_cat = adj.groupby("category").loss_value.sum()
cogs_cat = (-sales.assign(v=sales.qty_units * sales.product_code.map(cost)).merge(prod[["product_code", "category"]], on="product_code").groupby("category").v.sum())
shr_rate = (shr_cat / cogs_cat * 100).round(2).rename("loss_pct_of_cogs").reset_index()
shr_rate.to_csv(OUT / "shrinkage_rate_by_category.csv", index=False)

# ---------------------------------------------------------------- 5. suppliers
rec = mv[mv.movement_type == "Receipt"].merge(prod[["product_code", "supplier_id"]], on="product_code").groupby("supplier_id").size().rename("receipts")
sp = pos.merge(prod[["product_code", "supplier_id"]], on="product_code").groupby("supplier_id").agg(
    products=("product_code", "count"), below_minimum=("status", lambda s: (s == "Below minimum").sum()),
    stockout_before_delivery=("stockout_before_delivery", "sum"), stock_value=("stock_value", "sum")).reset_index()
sp = sup.merge(sp, on="supplier_id").merge(rec, on="supplier_id", how="left")
sp[["supplier_id", "supplier_name", "lead_time_days", "delivery_days", "products", "receipts", "below_minimum", "stockout_before_delivery", "stock_value"]].to_csv(OUT / "supplier_summary.csv", index=False)

# ---------------------------------------------------------------- 6. ABC summary and "what if the minimum were different?"
abc = pos.groupby("abc_class").agg(products=("product_code", "count"), sales_value=("sales_value_2025", "sum"),
                                   below_minimum=("status", lambda s: (s == "Below minimum").sum())).reset_index()
abc["share_of_sales_pct"] = (abc.sales_value / abc.sales_value.sum() * 100).round(1)
abc.round(0).to_csv(OUT / "abc_summary.csv", index=False)
sens = pd.DataFrame({"minimum_days": [7, 10, 14, 21, 28]})
sens["products_below"] = [int(((pos.days_of_cover < d) & (pos.avg_daily_sales > 0)).sum()) for d in sens.minimum_days]
sens["share_pct"] = (sens.products_below / len(pos) * 100).round(1)
sens.to_csv(OUT / "minimum_days_sensitivity.csv", index=False)

# ---------------------------------------------------------------- 7. headline numbers
dead = pos[pos.status == "No recent sales"]
over_all = pos[pos.status == "Overstocked"]
a_below = pos[(pos.abc_class == "A") & (pos.status == "Below minimum")]
cc = cat.set_index("category").days_of_cover
kpi = {
    "products": len(pos), "below_minimum": int((pos.status == "Below minimum").sum()),
    "below_minimum_pct": round((pos.status == "Below minimum").mean() * 100, 1),
    "below_minimum_dairy": int(((pos.status == "Below minimum") & (pos.category == "Dairy & Eggs")).sum()),
    "stockout_before_delivery": int(pos.stockout_before_delivery.sum()), "below_reorder_point_lead_time": int(pos.below_reorder_point.sum()),
    "a_class_below_minimum": len(a_below), "dairy_cover_days": cc["Dairy & Eggs"], "drinks_cover_days": cc["Drinks"], "grains_cover_days": cc["Grains & Cereals"],
    "overall_cover_days": round(pos.current_stock.mul(1).sum() / pos.avg_daily_sales.sum(), 1),
    "overstocked_products": len(over_all), "excess_stock_value": round(over_all.excess_value.sum()), "stock_value_total": round(pos.stock_value.sum()),
    "drinks_grains_stock_value_pct": round(pos[pos.category.isin(["Drinks", "Grains & Cereals"])].stock_value.sum() / pos.stock_value.sum() * 100, 1),
    "no_recent_sales_products": len(dead), "no_recent_sales_stock_value": round(dead.stock_value.sum()),
    "order_cost_to_fix_below_minimum": round(pos.suggested_order_cost.sum()), "order_units_to_fix": int(pos.suggested_order_units.sum()),
    "cogs_2025": round(cogs_year), "avg_stock_value": round(avg_inv), "turnover_times": round(turnover, 2), "days_inventory": round(365 / turnover, 0),
    "shrink_loss_value": round(adj.loss_value.sum()), "shrink_pct_of_cogs": round(adj.loss_value.sum() / cogs_year * 100, 2),
    "dairy_expiry_loss_value": round(shr[(shr.category == "Dairy & Eggs") & (shr.reason == "Expiry")].loss_value.sum()),
    "a_class_products": int((pos.abc_class == "A").sum()), "a_class_share_pct": float(abc.set_index("abc_class").share_of_sales_pct["A"]),
}
pd.Series(kpi).rename("value").to_csv(OUT / "kpis.csv", header=True)
print(pd.Series(kpi).to_string()); print(); print(cat.to_string(index=False)); print(); print(sens.to_string(index=False)); print()
print(abc.to_string(index=False)); print(); print(shr_rate.to_string(index=False)); print(); print(monthly.to_string(index=False))
print(); print(below[["product_code", "product_name", "category", "lead_time_days", "days_of_cover", "abc_class", "stockout_before_delivery"]].head(12).to_string(index=False))
print(); print(sp[["supplier_name","lead_time_days","products","below_minimum","stockout_before_delivery"]].to_string(index=False))
