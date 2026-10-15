"""Step 4 - build the budget-vs-actual P&L (line x depot x month) and the headline tables/charts.

Input : data/processed/gl_pnl.csv, budget_clean.csv, ../data/raw/budget_lines.csv, depots.csv
Output: data/processed/pnl_monthly.csv
        reports/tables/pnl_quarterly.csv, pnl_fy.csv, unallocated_spread.csv
        reports/figures/01_quarterly_opex_budget_vs_actual.png, 02_operating_margin_trend.png
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import RAW, PROCESSED, TABLES, FIGURES, FOCUS_YEAR, DEPOTS
import plot_style as ps

ps.setup()
P = ps.PALETTE
lines = pd.read_csv(RAW / "budget_lines.csv")
gl = pd.read_csv(PROCESSED / "gl_pnl.csv")
bud = pd.read_csv(PROCESSED / "budget_clean.csv")

act = gl.groupby(["period", "depot_id", "budget_line_id"], as_index=False).pnl_amount_ugx.sum().rename(columns={"pnl_amount_ugx": "actual_ugx"})

# --- spread lines with no depot (UNA) pro rata to the line's identified actuals in the same month -----------------
una = act[act.depot_id == "UNA"]
known = act[act.depot_id != "UNA"]
rows = []
for _, r in una.iterrows():
    k = known[(known.period == r.period) & (known.budget_line_id == r.budget_line_id)]
    w = k.set_index("depot_id").actual_ugx.clip(lower=0)
    if w.sum() <= 0:
        b = bud[(bud.period == r.period) & (bud.budget_line_id == r.budget_line_id)].set_index("depot_id").budget_ugx
        w = b if b.sum() > 0 else pd.Series({"KLA": 1.0})
    w = w / w.sum()
    for d, share in w.items():
        rows.append({"period": r.period, "depot_id": d, "budget_line_id": r.budget_line_id, "actual_ugx": r.actual_ugx * share})
spread = pd.DataFrame(rows)
pd.DataFrame({"unallocated_lines_ugx": [una.actual_ugx.sum()], "rows_spread": [len(una)]}).to_csv(TABLES / "unallocated_spread.csv", index=False)
print(f"Unallocated-depot amount spread pro rata: UGX {una.actual_ugx.sum() / 1e6:,.1f}m across {len(una)} line-months")
act = pd.concat([known, spread]).groupby(["period", "depot_id", "budget_line_id"], as_index=False).actual_ugx.sum()

pnl = act.merge(bud[["period", "depot_id", "budget_line_id", "budget_ugx"]], how="outer", on=["period", "depot_id", "budget_line_id"])
pnl[["actual_ugx", "budget_ugx"]] = pnl[["actual_ugx", "budget_ugx"]].fillna(0.0)
pnl = pnl.merge(lines[["budget_line_id", "budget_line", "section", "cost_group", "behaviour", "timing_eligible"]], on="budget_line_id")
pnl["fiscal_year"] = pnl.period.str[:4].astype(int)
pnl["month_no"] = pnl.period.str[5:7].astype(int)
pnl["quarter"] = pnl.fiscal_year.astype(str) + " Q" + ((pnl.month_no - 1) // 3 + 1).astype(str)
pnl["variance_ugx"] = pnl.actual_ugx - pnl.budget_ugx                  # + = actual above budget
pnl["profit_impact_ugx"] = np.where(pnl.section == "Revenue", pnl.variance_ugx, -pnl.variance_ugx)   # + = good for profit
pnl = pnl.sort_values(["period", "section", "budget_line_id", "depot_id"]).reset_index(drop=True)
pnl.to_csv(PROCESSED / "pnl_monthly.csv", index=False)
print(f"pnl_monthly rows: {len(pnl):,}")


def company(df, by):
    g = df.groupby(by + ["section"])[["actual_ugx", "budget_ugx"]].sum().unstack("section").fillna(0)
    out = pd.DataFrame(index=g.index)
    for kind in ("actual", "budget"):
        c = g[f"{kind}_ugx"]
        out[f"{kind}_revenue"] = c["Revenue"]
        out[f"{kind}_cogs"] = c["Cost of sales"]
        out[f"{kind}_gross_profit"] = c["Revenue"] - c["Cost of sales"]
        out[f"{kind}_opex"] = c["Operating expense"]
        out[f"{kind}_operating_profit"] = out[f"{kind}_gross_profit"] - c["Operating expense"]
        out[f"{kind}_gross_margin"] = out[f"{kind}_gross_profit"] / c["Revenue"]
        out[f"{kind}_operating_margin"] = out[f"{kind}_operating_profit"] / c["Revenue"]
    out["opex_variance_ugx"] = out.actual_opex - out.budget_opex
    out["opex_variance_pct"] = out.opex_variance_ugx / out.budget_opex
    return out.reset_index()


q = company(pnl, ["quarter"]); fy = company(pnl, ["fiscal_year"])
q.to_csv(TABLES / "pnl_quarterly.csv", index=False); fy.to_csv(TABLES / "pnl_fy.csv", index=False)
pd.set_option("display.width", 200)
print(fy[["fiscal_year", "actual_revenue", "actual_gross_margin", "actual_opex", "budget_opex", "opex_variance_pct",
          "actual_operating_margin", "budget_operating_margin"]].round(4).to_string(index=False))
print(q[["quarter", "budget_opex", "actual_opex", "opex_variance_ugx", "opex_variance_pct", "actual_operating_margin"]].round(4).to_string(index=False))

# --- figure 1: FY2025 quarterly opex, budget vs actual ----------------------------------------------------------------
f = q[q.quarter.str.startswith(str(FOCUS_YEAR))]
fig, ax = plt.subplots(figsize=(8, 4.4))
x = np.arange(4); w = 0.36
ax.bar(x - w / 2, f.budget_opex / 1e6, w, color=P["light"], label="Budget")
cols = [P["bad"] if v > 0.05 else P["primary"] for v in f.opex_variance_pct]
ax.bar(x + w / 2, f.actual_opex / 1e6, w, color=cols, label="Actual")
for i, r in enumerate(f.itertuples()):
    ax.text(i + w / 2, r.actual_opex / 1e6 + 2, f"{r.opex_variance_pct:+.1%}", ha="center", fontsize=9, fontweight="bold")
ax.set_xticks(x, [s[-2:] for s in f.quarter]); ax.set_ylabel("UGX million")
ax.set_title(f"Operating expenses FY{FOCUS_YEAR}: budget vs actual (full year {fy.set_index('fiscal_year').loc[FOCUS_YEAR, 'opex_variance_pct']:+.1%})")
ax.legend(frameon=False); ax.set_ylim(0, f.actual_opex.max() / 1e6 * 1.18)
fig.savefig(FIGURES / "01_quarterly_opex_budget_vs_actual.png"); plt.close(fig)

# --- figure 2: operating margin trend ---------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8, 4.2))
ax.plot(q.quarter, q.actual_operating_margin * 100, marker="o", color=P["primary"], lw=2.4, label="Actual")
ax.plot(q.quarter, q.budget_operating_margin * 100, marker="o", ls="--", color=P["grey"], label="Budget")
for r in q.itertuples():
    ax.annotate(f"{r.actual_operating_margin:.1%}", (r.quarter, r.actual_operating_margin * 100), textcoords="offset points",
                xytext=(0, 8), ha="center", fontsize=8.5)
ax.set_ylabel("Operating margin, %"); ax.set_title("Operating margin by quarter: rising, with a Q4 dip from annual cost lumps")
ax.legend(frameon=False); ax.set_ylim(8, 17)
plt.xticks(rotation=0, fontsize=8)
fig.savefig(FIGURES / "02_operating_margin_trend.png"); plt.close(fig)
