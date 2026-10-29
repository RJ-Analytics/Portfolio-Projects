"""
Step 4 - Make preview charts and the files I load into Tableau Public.

Reads  : data/clean/orders_clean.csv, data/output/*.csv, docs/cleaning_log.csv
Writes : images/*.png
         data/output/tableau_data.xlsx  (one workbook, one sheet per table)
         data/output/tableau_orders.csv (every order, one flat table)
Run:  python python/04_charts_and_exports.py
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN, OUT, IMG, DOCS = ROOT / "data" / "clean", ROOT / "data" / "output", ROOT / "images", ROOT / "docs"
IMG.mkdir(exist_ok=True)

BLUE, BRASS, GREY, INK, MUTED, RULE = "#2A6CB0", "#9E6B12", "#8A97A8", "#14233B", "#5B6B82", "#DDE3EC"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": RULE, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
k = lambda x, _: f"{x/1000:.0f}k"

monthly = pd.read_csv(OUT / "monthly_sales.csv", parse_dates=["month_start"])
fc = pd.read_csv(OUT / "forecast_h1_2026.csv", parse_dates=["month_start"])
cat = pd.read_csv(OUT / "category_summary_2025.csv")
dow = pd.read_csv(OUT / "sales_by_weekday_2025.csv")
bt = pd.read_csv(OUT / "backtest_results.csv")
kpi = pd.read_csv(OUT / "kpis.csv", index_col=0).value
log = pd.read_csv(DOCS / "cleaning_log.csv")
M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# ---------------------------------------------------------------- 1. dashboard preview
fig = plt.figure(figsize=(13, 8.2), facecolor="white")
gs = fig.add_gridspec(3, 2, height_ratios=[0.55, 2.2, 1.9], hspace=0.55, wspace=0.22, left=0.115, right=0.97, top=0.93, bottom=0.07)
fig.text(0.115, 0.965, "Retail sales dashboard  |  2025 with a six-month forecast", fontsize=15, fontweight="bold", color=INK, ha="left")

ax = fig.add_subplot(gs[0, :]); ax.axis("off")
tiles = [("SALES 2025", f"{float(kpi.sales_2025)/1e6:.2f}M"), ("ORDERS 2025", f"{int(float(kpi.orders_2025)):,}"),
         ("AVG ORDER VALUE", f"{float(kpi.avg_order_value_2025):.0f}"), ("GROWTH VS 2024", f"+{kpi.yoy_growth_pct}%"),
         ("FORECAST JAN-JUN 2026", f"{float(kpi.forecast_h1_2026)/1e3:.0f}k")]
for i, (lab, val) in enumerate(tiles):
    x = i / 5 + 0.005
    ax.add_patch(plt.Rectangle((x, 0.05), 0.185, 0.9, transform=ax.transAxes, fc="#EAF0F7", ec="none", clip_on=False))
    ax.text(x + 0.012, 0.68, lab, transform=ax.transAxes, fontsize=8.5, color=MUTED)
    ax.text(x + 0.012, 0.22, val, transform=ax.transAxes, fontsize=19, color=INK, fontweight="bold")

ax = fig.add_subplot(gs[1, :])
m24, m25 = monthly[monthly.year == 2024].sales.values, monthly[monthly.year == 2025].sales.values
x = range(12)
ax.plot(x, m24, color=GREY, lw=2, label="2024 actual"); ax.plot(x, m25, color=BLUE, lw=2.4, label="2025 actual")
xf = range(12, 18)
ax.plot([11, *xf], [m25[-1], *fc.forecast], color=BRASS, lw=2.4, ls="--", label="Jan–Jun 2026 forecast")
ax.fill_between(xf, fc.low, fc.high, color=BRASS, alpha=0.16, lw=0)
ax.plot(xf, fc.forecast, "o", color=BRASS, ms=5, mec="white", mew=1.2)
ax.axvline(11.5, color=RULE, lw=1)
ax.set_xticks(range(18)); ax.set_xticklabels(M + M[:6], fontsize=9)
ax.text(5.5, -0.16, "2025", transform=ax.get_xaxis_transform(), ha="center", fontsize=9, color=MUTED)
ax.text(14.5, -0.16, "2026", transform=ax.get_xaxis_transform(), ha="center", fontsize=9, color=MUTED)
ax.yaxis.set_major_formatter(mt.FuncFormatter(k)); ax.set_ylim(0, 175000)
ax.grid(axis="y", color=RULE, lw=0.8); ax.set_axisbelow(True)
ax.set_title("Monthly sales: November and December carry the year", loc="left", fontsize=11.5, color=INK, fontweight="bold")
ax.annotate("Dec 2025 peak", xy=(11, m25[-1]), xytext=(8.3, 163000), fontsize=9, color=INK, arrowprops=dict(arrowstyle="-", color=MUTED))
ax.annotate("shaded = 80% range", xy=(15, fc.high[3]), xytext=(14.2, 135000), fontsize=8.5, color=BRASS)
ax.legend(frameon=False, loc="upper left", fontsize=9, ncol=3, bbox_to_anchor=(0, 1.0))

ax = fig.add_subplot(gs[2, 0])
c = cat.sort_values("sales")
cols = [BLUE if s in ("Groceries", "Household") else GREY for s in c.category]
ax.barh(c.category, c.share_pct, color=cols, height=0.62)
for i, v in enumerate(c.share_pct): ax.text(v + 0.8, i, f"{v:.0f}%", va="center", fontsize=9, color=INK)
ax.set_xlim(0, 48); ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False)
ax.set_title(f"Groceries + Household = {kpi.top2_category_share_pct}% of 2025 sales", loc="left", fontsize=11, color=INK, fontweight="bold")

ax = fig.add_subplot(gs[2, 1])
cols = [BLUE if d in ("Friday", "Saturday") else GREY for d in dow.day_of_week]
ax.bar([d[:3] for d in dow.day_of_week], dow.avg_daily_sales, color=cols, width=0.62)
for i, v in enumerate(dow.avg_daily_sales): ax.text(i, v + 70, f"{v/1000:.1f}k", ha="center", fontsize=9, color=INK)
ax.yaxis.set_visible(False); ax.spines["left"].set_visible(False); ax.set_ylim(0, 5400)
ax.set_title("Friday and Saturday are the busiest days", loc="left", fontsize=11, color=INK, fontweight="bold")
fig.text(0.97, 0.015, "Synthetic data created for portfolio purposes", fontsize=8, color=MUTED, ha="right")
fig.savefig(IMG / "dashboard_preview.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 2. backtest comparison
fig, ax = plt.subplots(figsize=(9, 3.8))
b = bt.sort_values("MAPE_pct", ascending=False)
cols = [BRASS if m.startswith("4") else GREY for m in b.method]
ax.barh(b.method.str[2:], b.MAPE_pct, color=cols, height=0.6)
for i, v in enumerate(b.MAPE_pct): ax.text(v + 0.3, i, f"{v}%", va="center", fontsize=10, color=INK)
ax.set_xlim(0, 24); ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False)
ax.set_title("Backtest, Jul–Dec 2025: average % error of four forecasting methods", loc="left", fontsize=11.5, color=INK, fontweight="bold")
fig.text(0.01, 0.01, "Lower is better. Each method only saw data up to June 2025.", fontsize=8.5, color=MUTED)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(IMG / "backtest_comparison.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 3. cleaning issues
iss = log[(log.rows_affected > 0) & ~log.step.str.match(r"^(1|16) ") & ~log.issue.str.contains("Leading/trailing")].copy()
iss = iss.sort_values("rows_affected").tail(12)
fig, ax = plt.subplots(figsize=(10, 5.4))
ax.barh(iss.issue.str.slice(0, 62), iss.rows_affected, color=BLUE, height=0.62)
for i, v in enumerate(iss.rows_affected): ax.text(v + 40, i, f"{v:,}", va="center", fontsize=9, color=INK)
ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False, labelsize=9)
ax.set_xlim(0, iss.rows_affected.max() * 1.12)
ax.set_title("The 12 biggest problems found in 17,446 raw rows", loc="left", fontsize=11.5, color=INK, fontweight="bold")
fig.tight_layout(); fig.savefig(IMG / "cleaning_issues.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 4. Tableau files
orders = pd.read_csv(CLEAN / "orders_clean.csv")
customers = pd.read_csv(CLEAN / "customers_clean.csv")
area = customers.set_index("customer_id").area.to_dict(); area["WALK-IN"] = "Unknown"
orders["customer_area"] = orders.customer_id.map(area)
orders["sales_amount"] = orders.total_amount.where(orders.is_sale, 0)       # cancelled/returned carry 0 sales
tab = orders.drop(columns=["estimated_row"])
tab.to_csv(OUT / "tableau_orders.csv", index=False)
# Wide table for the Tableau line chart: one column per line (Tableau's "Measure Values" shelf draws each as a line)
wide = monthly[["month_start", "sales", "sales_last_year"]].rename(columns={"sales": "actual"}).copy()
wide = pd.concat([wide, fc[["month_start", "forecast", "low", "high", "cautious_forecast"]]], ignore_index=True)
wide["year"] = wide.month_start.dt.year
wide.loc[wide.month_start == "2025-12-01", ["forecast", "low", "high"]] = wide.loc[wide.month_start == "2025-12-01", "actual"].values[0]  # joins the lines
wide.loc[wide.month_start < "2025-12-01", ["forecast", "low", "high"]] = None
wide.to_csv(OUT / "tableau_actual_vs_forecast.csv", index=False)
dow = dow.assign(day_number=range(1, 8))

with pd.ExcelWriter(OUT / "tableau_data.xlsx", engine="openpyxl") as xw:
    tab.to_excel(xw, "Orders", index=False)
    monthly.to_excel(xw, "Monthly", index=False)
    wide.to_excel(xw, "Actual_vs_Forecast", index=False)
    cat.to_excel(xw, "Category_2025", index=False)
    pd.read_csv(OUT / "product_ranking_2025.csv").to_excel(xw, "Products_ABC_2025", index=False)
    pd.read_csv(OUT / "promo_uplift_2025.csv").to_excel(xw, "Promo_uplift_2025", index=False)
    dow.to_excel(xw, "Weekday_2025", index=False)
    for ws in xw.book.worksheets:
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(28, max(10, len(str(col[0].value)) + 3))
print("done:", [p.name for p in IMG.iterdir()], (OUT / "tableau_data.xlsx").stat().st_size // 1024, "KB")
