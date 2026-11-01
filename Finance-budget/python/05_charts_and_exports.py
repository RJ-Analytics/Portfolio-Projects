"""
Step 5 - Preview charts and the files I load into Tableau Public.

Reads  : data/clean/*.csv, data/output/*.csv, docs/cleaning_log.csv
Writes : images/*.png, data/output/tableau_finance_data.xlsx
Run:  python python/05_charts_and_exports.py
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN, OUT, IMG, DOCS = ROOT / "data/clean", ROOT / "data/output", ROOT / "images", ROOT / "docs"
IMG.mkdir(exist_ok=True)
BLUE, BRASS, GREY, RED, INK, MUTED, RULE = "#2A6CB0", "#9E6B12", "#8A97A8", "#B5402F", "#14233B", "#5B6B82", "#DDE3EC"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": RULE, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
k = lambda x, _: f"{x/1000:.0f}k"
summ = pd.read_csv(CLEAN / "monthly_summary.csv", parse_dates=["month_start"])
fc = pd.read_csv(OUT / "forecast_h1_2026.csv", parse_dates=["month_start"])
b25 = pd.read_csv(OUT / "budget_vs_actual_2025.csv")
bt = pd.read_csv(OUT / "backtest_results.csv")
kpi = pd.read_csv(OUT / "kpis.csv", index_col=0).value
log = pd.read_csv(DOCS / "cleaning_log.csv")
M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# ---------------------------------------------------------------- 1. dashboard preview
fig = plt.figure(figsize=(13, 8.2), facecolor="white")
gs = fig.add_gridspec(3, 2, height_ratios=[0.55, 2.2, 1.9], hspace=0.55, wspace=0.25, left=0.14, right=0.97, top=0.93, bottom=0.07)
fig.text(0.14, 0.965, "Finance dashboard  |  2025 budget vs actual with a six-month revenue forecast", fontsize=15, fontweight="bold", color=INK)
ax = fig.add_subplot(gs[0, :]); ax.axis("off")
tiles = [("REVENUE 2025", f"{float(kpi.revenue_2025)/1e6:.1f}M"), ("COSTS VS BUDGET", f"+{kpi.opex_over_budget_pct}%"),
         ("H1 2026 FORECAST", f"{float(kpi.forecast_h1_2026)/1e6:.1f}M"), ("OPERATING MARGIN 2025", f"{kpi.operating_margin_2025_pct}%"),
         ("REVENUE GROWTH 2025", f"+{kpi.revenue_growth_2025_pct}%")]
for i, (lab, val) in enumerate(tiles):
    x = i / 5 + 0.005
    ax.add_patch(plt.Rectangle((x, 0.05), 0.185, 0.9, transform=ax.transAxes, fc="#EAF0F7", ec="none", clip_on=False))
    ax.text(x + 0.012, 0.68, lab, transform=ax.transAxes, fontsize=8.5, color=MUTED); ax.text(x + 0.012, 0.22, val, transform=ax.transAxes, fontsize=19, color=INK, fontweight="bold")

ax = fig.add_subplot(gs[1, :])
act = summ.revenue.values; x = range(36)
ax.plot(x, act, color=BLUE, lw=2.2, label="Actual revenue")
ax.plot(list(range(24, 36)), summ.budget_revenue.values[24:], color=GREY, lw=1.6, ls=":", label="2025 budget")
xf = range(36, 42)
ax.plot([35, *xf], [act[-1], *fc.forecast], color=BRASS, lw=2.4, ls="--", label="Forecast Jan–Jun 2026")
ax.fill_between(xf, fc.low, fc.high, color=BRASS, alpha=0.16, lw=0); ax.plot(xf, fc.forecast, "o", color=BRASS, ms=5, mec="white", mew=1.2)
ax.plot([6], [act[6]], "o", color=BLUE, mfc="white", ms=7); ax.annotate("Jul 2023 estimated\n(sheet was blank)", xy=(6, act[6]), xytext=(8, 255000), fontsize=8.5, color=MUTED, arrowprops=dict(arrowstyle="-", color=MUTED))
ax.axvline(35.5, color=RULE, lw=1)
ax.set_xticks([0, 6, 12, 18, 24, 30, 36, 41]); ax.set_xticklabels(["Jan 23", "Jul 23", "Jan 24", "Jul 24", "Jan 25", "Jul 25", "Jan 26", "Jun 26"], fontsize=9)
ax.yaxis.set_major_formatter(mt.FuncFormatter(k)); ax.set_ylim(250000, 520000); ax.grid(axis="y", color=RULE, lw=0.8); ax.set_axisbelow(True)
ax.set_title("Monthly revenue: steady growth, a dip in January and February, then recovery", loc="left", fontsize=11.5, color=INK, fontweight="bold")
ax.legend(frameon=False, loc="upper left", fontsize=9, ncol=3)

ax = fig.add_subplot(gs[2, 0])
c = b25[b25.line != "TOTAL OPERATING COSTS"].sort_values("variance_pct")
cols = [RED if v > 1 else GREY for v in c.variance_pct]
ax.barh(c.line, c.variance_pct, color=cols, height=0.62)
for i, v in enumerate(c.variance_pct): ax.text(v + (0.15 if v >= 0 else -0.15), i, f"{v:+.1f}%", va="center", ha="left" if v >= 0 else "right", fontsize=8.5, color=INK)
ax.axvline(0, color=MUTED, lw=1); ax.set_xlim(-5, 8); ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False, labelsize=8.5)
ax.set_title(f"Costs finished {kpi.opex_over_budget_pct}% over budget; transport leads", loc="left", fontsize=11, color=INK, fontweight="bold")

ax = fig.add_subplot(gs[2, 1])
m25 = pd.read_csv(OUT / "opex_monthly_2025.csv")
over = m25.cumulative_actual - m25.cumulative_budget
ax.plot(range(12), over, color=RED, lw=2.4); ax.fill_between(range(12), 0, over, color=RED, alpha=0.10, lw=0); ax.plot([11], [over.iloc[-1]], "o", color=RED, ms=6, mec="white", mew=1.2)
ax.text(10.7, over.iloc[-1] + 3500, f"{over.iloc[-1]/1000:.1f}k", ha="right", fontsize=10, color=INK, fontweight="bold")
ax.axhline(0, color=MUTED, lw=1); ax.set_xticks(range(12)); ax.set_xticklabels(M, fontsize=8.5); ax.set_ylim(-4000, 36000)
ax.yaxis.set_major_formatter(mt.FuncFormatter(k)); ax.grid(axis="y", color=RULE, lw=0.8); ax.set_axisbelow(True)
ax.set_title("Running overspend vs budget builds up through the year", loc="left", fontsize=11, color=INK, fontweight="bold")
fig.text(0.97, 0.015, "Synthetic data created for portfolio purposes", fontsize=8, color=MUTED, ha="right")
fig.savefig(IMG / "dashboard_preview.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 2. backtest comparison
fig, ax = plt.subplots(figsize=(9, 3.8))
b = bt.sort_values("MAPE_pct", ascending=False)
ax.barh(b.method.str[2:], b.MAPE_pct, color=[BRASS if m.startswith("4") else GREY for m in b.method], height=0.6)
for i, v in enumerate(b.MAPE_pct): ax.text(v + 0.2, i, f"{v}%", va="center", fontsize=10, color=INK)
ax.set_xlim(0, 12.5); ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False)
ax.set_title("Backtest, Jul–Dec 2025: average % error of four forecasting methods", loc="left", fontsize=11.5, color=INK, fontweight="bold")
fig.text(0.01, 0.01, "Lower is better. Each method only saw data up to June 2025.", fontsize=8.5, color=MUTED)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(IMG / "backtest_comparison.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 3. cleaning issues
iss = log[(log.rows_affected > 0) & ~log.step.str.match(r"^(1|6) ") & ~log.issue.str.contains("Final table|Whole month|Budget sheets with months")].sort_values("rows_affected").tail(11)
fig, ax = plt.subplots(figsize=(10.5, 5))
ax.barh(iss.issue.str.slice(0, 66), iss.rows_affected, color=BLUE, height=0.62)
for i, v in enumerate(iss.rows_affected): ax.text(v + 4, i, f"{v:,}", va="center", fontsize=9, color=INK)
ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False); ax.tick_params(left=False, labelsize=8.5); ax.set_xlim(0, iss.rows_affected.max() * 1.12)
ax.set_title("Problems fixed while combining the monthly sheets", loc="left", fontsize=11.5, color=INK, fontweight="bold")
fig.tight_layout(); fig.savefig(IMG / "cleaning_issues.png", dpi=130); plt.close(fig)

# ---------------------------------------------------------------- 4. Tableau workbook
acc = pd.read_csv(CLEAN / "accounts_monthly_clean.csv")
acc["variance"] = acc.actual - acc.budget
acc["variance_pct"] = (acc.variance / acc.budget.where(acc.budget != 0)).round(4)
with pd.ExcelWriter(OUT / "tableau_finance_data.xlsx", engine="openpyxl") as xw:
    acc.to_excel(xw, "Accounts_monthly", index=False)
    summ.to_excel(xw, "Monthly_summary", index=False)
    pd.read_csv(OUT / "tableau_revenue_actual_vs_forecast.csv").to_excel(xw, "Revenue_vs_forecast", index=False)
    b25.to_excel(xw, "Budget_vs_actual_2025", index=False)
    m25.to_excel(xw, "Opex_cumulative_2025", index=False)
    pd.read_csv(OUT / "yearly_summary.csv").to_excel(xw, "Yearly_summary", index=False)
    for ws in xw.book.worksheets:
        ws.freeze_panes = "A2"
        for col in ws.columns: ws.column_dimensions[col[0].column_letter].width = min(26, max(10, len(str(col[0].value)) + 3))
print("done")
