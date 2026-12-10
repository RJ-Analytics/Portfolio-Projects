"""
Step 5 - Preview charts and the files I load into Tableau Public.

Reads  : data/output/*.csv, docs/cleaning_log.csv
Writes : images/*.png, data/output/tableau_inventory_data.xlsx
Run:  python python/05_charts_and_exports.py
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT, IMG, DOCS = ROOT / "data" / "output", ROOT / "images", ROOT / "docs"
IMG.mkdir(exist_ok=True)
RED, BRASS, BLUE, GREY, INK, MUTED, RULE = "#B5402F", "#9E6B12", "#2A6CB0", "#8A97A8", "#14233B", "#5B6B82", "#DDE3EC"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": RULE, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
pos = pd.read_csv(OUT / "stock_position.csv"); cat = pd.read_csv(OUT / "category_cover.csv"); kpi = pd.read_csv(OUT / "kpis.csv", index_col=0).value
below = pd.read_csv(OUT / "below_minimum_products.csv"); log = pd.read_csv(DOCS / "cleaning_log.csv")
MINC, OVER = 14, 35

# ---------------------------------------------------------------- 1. dashboard preview
fig = plt.figure(figsize=(13, 8.2), facecolor="white")
gs = fig.add_gridspec(3, 2, height_ratios=[0.5, 2.1, 2.0], hspace=0.55, wspace=0.42, left=0.17, right=0.97, top=0.93, bottom=0.07)
fig.text(0.17, 0.965, "Inventory dashboard  |  stock position at 31 Dec 2025", fontsize=15, fontweight="bold", color=INK)
ax = fig.add_subplot(gs[0, :]); ax.axis("off")
tiles = [("PRODUCTS", f"{int(kpi.products)}"), ("BELOW 14-DAY MINIMUM", f"{int(kpi.below_minimum)}  ({kpi.below_minimum_pct:.0f}%)"),
         ("DAIRY DAYS OF COVER", f"{kpi.dairy_cover_days:.0f} days"), ("STOCK VALUE (UGX)", f"{kpi.stock_value_total/1e6:.0f}M"),
         ("CASH IN OVERSTOCK (UGX)", f"{kpi.excess_stock_value/1e6:.0f}M")]
for i, (lab, val) in enumerate(tiles):
    x = i / 5 + 0.005
    ax.add_patch(plt.Rectangle((x, 0.05), 0.185, 0.9, transform=ax.transAxes, fc="#EAF0F7", ec="none", clip_on=False))
    ax.text(x + 0.012, 0.68, lab, transform=ax.transAxes, fontsize=8.2, color=MUTED)
    ax.text(x + 0.012, 0.20, val, transform=ax.transAxes, fontsize=18, color=RED if "BELOW" in lab else INK, fontweight="bold")

ax = fig.add_subplot(gs[1, :])
c = cat.sort_values("days_of_cover", ascending=False)
cols = [RED if v < MINC else BRASS if v > OVER else BLUE for v in c.days_of_cover]
ax.barh(c.category, c.days_of_cover, color=cols, height=0.62)
for i, v in enumerate(c.days_of_cover): ax.text(v + 0.8, i, f"{v:.0f} days", va="center", fontsize=9.5, color=INK, bbox=dict(fc="white", ec="none", pad=0.6), zorder=5)
ax.axvline(MINC, color=RED, lw=1.4, ls="--"); ax.axvline(OVER, color=BRASS, lw=1.4, ls="--")
ax.text(MINC + .4, 9.55, "14-day minimum", color=RED, fontsize=8.8, va="bottom"); ax.text(OVER + .4, 9.55, "35-day overstock line", color=BRASS, fontsize=8.8, va="bottom")
ax.set_xlim(0, 68); ax.set_ylim(-0.6, 10.3); ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False, labelsize=9.5)
ax.set_title("Dairy has 9 days of stock left; drinks and grains hold almost two months", loc="left", fontsize=11.5, fontweight="bold", color=INK)

ax = fig.add_subplot(gs[2, 0])
bc = pos[pos.status == "Below minimum"].groupby("category").size().sort_values()
ax.barh(bc.index, bc.values, color=RED, height=0.6)
for i, v in enumerate(bc.values): ax.text(v + 0.3, i, str(v), va="center", fontsize=9.5, color=INK)
ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False, labelsize=9); ax.set_xlim(0, 21)
ax.set_title("27 products below minimum: 17 are dairy", loc="left", fontsize=11, fontweight="bold", color=INK)

ax = fig.add_subplot(gs[2, 1])
t = below.sort_values("days_of_cover").head(10).iloc[::-1]
lab = [f"{n[:34]}" + ("  (A)" if a == "A" else "") for n, a in zip(t.product_name, t.abc_class)]
ax.barh(lab, t.days_of_cover, color=[RED if a == "A" else "#D9A79F" for a in t.abc_class], height=0.6)
for i, v in enumerate(t.days_of_cover): ax.text(v + 0.2, i, f"{v:.1f}", va="center", fontsize=9, color=INK)
ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False, labelsize=8.5); ax.set_xlim(0, 8)
ax.set_title("Ten most urgent (days of cover; A = top sellers)", loc="left", fontsize=11, fontweight="bold", color=INK)
fig.text(0.97, 0.015, "Synthetic data created for portfolio purposes", fontsize=8, color=MUTED, ha="right")
fig.savefig(IMG / "dashboard_preview.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 2. cleaning issues
skip = ("C1 ", "E ", "B1 ")
iss = log[(log.rows_affected > 0) & ~log.step.str.startswith(skip)].copy()
iss = iss[~iss.issue.str.contains("disagrees")].sort_values("rows_affected").tail(12)
fig, ax = plt.subplots(figsize=(10.5, 5.4))
ax.barh(iss.issue.str.slice(0, 70), iss.rows_affected, color=BLUE, height=0.62)
for i, v in enumerate(iss.rows_affected): ax.text(v + iss.rows_affected.max() * .01, i, f"{v:,}", va="center", fontsize=9, color=INK)
ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False, labelsize=8.6); ax.set_xlim(0, iss.rows_affected.max() * 1.12)
n_raw = int(log[log.step == "C1 Load"].rows_affected.iloc[0])
ax.set_title(f"The 12 biggest problems found ({n_raw:,} raw movement rows)", loc="left", fontsize=11.5, fontweight="bold", color=INK)
fig.tight_layout(); fig.savefig(IMG / "cleaning_issues.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 3. will it run out before the delivery arrives?
b = pos[pos.status == "Below minimum"]
fig, ax = plt.subplots(figsize=(9, 5.6))
ax.plot([0, 12], [0, 12], color=MUTED, lw=1, ls="--"); ax.text(10.6, 11.0, "cover = lead time", fontsize=8.5, color=MUTED, rotation=33)
risk = b.stockout_before_delivery
ax.scatter(b.lead_time_days[~risk] + (pd.Series(range(len(b[~risk])), index=b[~risk].index) % 5 - 2) * 0.05, b.days_of_cover[~risk], s=60, color=BLUE, edgecolor="white", lw=1.2, label="Cover is longer than the lead time")
ax.scatter(b.lead_time_days[risk], b.days_of_cover[risk], s=80, color=RED, edgecolor="white", lw=1.2, label="Runs out before a new order can arrive", zorder=3)
for _, r in b[risk].iterrows(): ax.annotate(r.product_name[:28], (r.lead_time_days, r.days_of_cover), xytext=(8, -12), textcoords="offset points", fontsize=8.5, color=INK)
ax.set_xlim(0, 11.5); ax.set_ylim(0, 14.5); ax.set_xlabel("Supplier lead time (days)"); ax.set_ylabel("Days of cover left")
ax.grid(color=RULE, lw=.8); ax.set_axisbelow(True); ax.legend(frameon=False, loc="upper left", fontsize=9)
ax.set_title("27 low products: the ones under the line cannot be saved by ordering today", loc="left", fontsize=11.5, fontweight="bold", color=INK)
fig.tight_layout(); fig.savefig(IMG / "lead_time_risk.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 4. Tableau workbook
with pd.ExcelWriter(OUT / "tableau_inventory_data.xlsx", engine="openpyxl") as xw:
    pos.to_excel(xw, "Stock_Position", index=False)
    cat.to_excel(xw, "Category_Cover", index=False)
    below.to_excel(xw, "Below_Minimum", index=False)
    pd.read_csv(OUT / "monthly_stock.csv").to_excel(xw, "Monthly_Stock", index=False)
    pd.read_csv(OUT / "shrinkage_by_category_reason.csv").to_excel(xw, "Shrinkage", index=False)
    pd.read_csv(OUT / "supplier_summary.csv").to_excel(xw, "Supplier_Summary", index=False)
    pd.read_csv(OUT / "abc_summary.csv").to_excel(xw, "ABC_Summary", index=False)
    for ws in xw.book.worksheets:
        ws.freeze_panes = "A2"
        for col in ws.columns: ws.column_dimensions[col[0].column_letter].width = min(30, max(10, len(str(col[0].value)) + 3))
print("done:", sorted(p.name for p in IMG.iterdir()))
