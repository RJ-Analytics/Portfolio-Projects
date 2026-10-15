"""Step 5 - split every variance into volume, price/rate and timing; rank lines; build the exception list.

Method (full write-up in docs/03_variance_method.md), all at line x depot x month grain:
  Variable lines : volume = (actual qty - budget qty) x budget rate ;  price = (actual rate - budget rate) x actual qty
  Fixed lines    : the whole variance is price/rate
  Timing lines   : (lump sums, phased campaigns) timing = monthly variance - the line's full-year variance spread on
                   budget phasing, so timing nets to zero over the year; the remainder is price
Variance = actual - budget (positive = actual above budget). Profit impact flips the sign for cost lines.

Input : data/processed/pnl_monthly.csv, drivers_actual.csv, drivers_budget.csv
Output: data/processed/variance_monthly.csv ; reports/tables/*.csv ; figures 03-06
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import PROCESSED, TABLES, FIGURES, FOCUS_YEAR, EXCEPTION_MIN_ABS_UGX, EXCEPTION_MIN_PCT
import plot_style as ps

ps.setup(); P = ps.PALETTE
pnl = pd.read_csv(PROCESSED / "pnl_monthly.csv")
da = pd.read_csv(PROCESSED / "drivers_actual.csv").rename(columns={"qty": "qty_a"})[["period", "depot_id", "driver", "qty_a"]]
db = pd.read_csv(PROCESSED / "drivers_budget.csv").rename(columns={"qty": "qty_b"})


def driver_for(line, section):
    if line.startswith(("REV-", "COGS-")) and line not in ("COGS-FRT", "COGS-SHR"):
        return "cases_" + line[-3:]
    return {"COGS-FRT": "cases_sold", "COGS-SHR": "net_sales_ugx", "ALW": "cases_sold", "COM": "net_sales_ugx", "FUEL": "fuel_litres",
            "REP": "delivery_km", "LAB": "cases_sold", "THIRD": "cases_sold", "BANK": "net_sales_ugx", "BAD": "net_sales_ugx"}.get(line)


pnl["driver"] = [driver_for(l, s) if b == "Variable" else None for l, s, b in zip(pnl.budget_line_id, pnl.section, pnl.behaviour)]
v = pnl.merge(da, how="left", on=["period", "depot_id", "driver"]).merge(db, how="left", on=["period", "depot_id", "driver"])

# --- volume and price (variable lines) ---------------------------------------------------------------------------------------
var = v.variance_ugx
ok = (v.behaviour == "Variable") & (v.qty_b > 0) & (v.qty_a > 0) & (v.budget_ugx > 0)
v["rate_b"] = np.where(ok, v.budget_ugx / v.qty_b, np.nan)
v["rate_a"] = np.where(ok, v.actual_ugx / v.qty_a, np.nan)
v["volume_ugx"] = np.where(ok, (v.qty_a - v.qty_b) * v.rate_b, 0.0)
v["timing_ugx"] = 0.0

# --- timing (lump-sum and phased lines) ------------------------------------------------------------------------------------------
t = v.timing_eligible == "Y"
g = v[t].groupby(["fiscal_year", "depot_id", "budget_line_id"])
fy_var = g.variance_ugx.transform("sum"); fy_bud = g.budget_ugx.transform("sum")
v.loc[t, "timing_ugx"] = np.where(fy_bud > 0, v.loc[t, "variance_ugx"] - fy_var * v.loc[t, "budget_ugx"] / fy_bud.replace(0, np.nan), 0.0)
v["price_ugx"] = v.variance_ugx - v.volume_ugx - v.timing_ugx
assert np.allclose(v.volume_ugx + v.price_ugx + v.timing_ugx, v.variance_ugx)
assert abs(v[t].groupby(["fiscal_year", "depot_id", "budget_line_id"]).timing_ugx.sum()).max() < 1, "timing must net to zero in the year"
v.to_csv(PROCESSED / "variance_monthly.csv", index=False)

ox = v[v.section == "Operating expense"].copy()
FY = FOCUS_YEAR
m = lambda x: round(x / 1e6, 2)

# --- quarterly decomposition -------------------------------------------------------------------------------------------------------------
qd = ox.groupby("quarter")[["budget_ugx", "actual_ugx", "variance_ugx", "volume_ugx", "price_ugx", "timing_ugx"]].sum().reset_index()
qd["variance_pct"] = qd.variance_ugx / qd.budget_ugx
qd.to_csv(TABLES / "opex_quarterly_variance.csv", index=False)
print((qd.set_index("quarter") / 1e6).round(2).drop(columns="variance_pct").assign(pct=qd.set_index("quarter").variance_pct.round(4)).to_string())

# --- line ranking and Pareto for the focus year -----------------------------------------------------------------------------------------------------------
ln = ox[ox.fiscal_year == FY].groupby(["budget_line_id", "budget_line", "cost_group", "behaviour"])[
    ["budget_ugx", "actual_ugx", "variance_ugx", "volume_ugx", "price_ugx", "timing_ugx"]].sum().reset_index()
ln["variance_pct"] = ln.variance_ugx / ln.budget_ugx
ln["abs_var"] = ln.variance_ugx.abs()
ln = ln.sort_values("abs_var", ascending=False).reset_index(drop=True)
ln["rank"] = ln.index + 1
ln["share_of_abs_variance"] = ln.abs_var / ln.abs_var.sum()
ln["cumulative_share"] = ln.share_of_abs_variance.cumsum()
ln.drop(columns="abs_var").to_csv(TABLES / "opex_line_variance_fy.csv", index=False)
print("\nTop lines FY%d (UGX m):" % FY)
print(ln.head(8).assign(**{c: lambda d, c=c: d[c] / 1e6 for c in ["budget_ugx", "variance_ugx", "volume_ugx", "price_ugx", "timing_ugx"]})[
    ["budget_line", "budget_ugx", "variance_ugx", "volume_ugx", "price_ugx", "timing_ugx", "cumulative_share"]].round(2).to_string(index=False))
adv = ln[ln.variance_ugx > 0].sort_values("variance_ugx", ascending=False)
print(f"adverse lines: {len(adv)}; top 4 = {adv.head(4).variance_ugx.sum() / adv.variance_ugx.sum():.0%} of adverse variance")

# --- exception list (monthly, one row per budget line; depot drill-down is in the dashboard) -------------------------------------------
lm = ox.groupby(["fiscal_year", "period", "budget_line_id", "budget_line", "cost_group"], as_index=False)[
    ["budget_ugx", "actual_ugx", "variance_ugx", "volume_ugx", "price_ugx", "timing_ugx"]].sum()
# full month grid per line so that "adjacent month" really means the calendar neighbour
meta = lm.drop_duplicates("budget_line_id").set_index("budget_line_id")[["budget_line", "cost_group"]]
grid = pd.MultiIndex.from_product([meta.index, sorted(lm.period.unique())], names=["budget_line_id", "period"]).to_frame(index=False)
lm = grid.merge(lm.drop(columns=["budget_line", "cost_group", "fiscal_year"]), how="left", on=["budget_line_id", "period"]).fillna(0.0)
lm = lm.join(meta, on="budget_line_id"); lm["fiscal_year"] = lm.period.str[:4].astype(int)
lm["abs_var"] = lm.variance_ugx.abs()
lm["var_pct"] = np.where(lm.budget_ugx > 0, lm.variance_ugx / lm.budget_ugx, np.nan)
lm["is_exception"] = (lm.abs_var >= EXCEPTION_MIN_ABS_UGX) & ((lm.var_pct.abs() >= EXCEPTION_MIN_PCT) | lm.var_pct.isna())
comp = lm[["volume_ugx", "price_ugx", "timing_ugx"]].abs().idxmax(axis=1).str.replace("_ugx", "")
lm["main_driver"] = comp.map({"volume": "Volume", "price": "Price / rate", "timing": "Timing"})
# a flag that is cancelled by the opposite movement in the next / previous month is posting-lag noise, not a leak
lm = lm.sort_values(["budget_line_id", "period"]).reset_index(drop=True)
for k, name in ((-1, "nxt"), (1, "prv")):
    other = lm.groupby("budget_line_id").variance_ugx.shift(k)
    lm[name] = (np.sign(other) == -np.sign(lm.variance_ugx)) & (other.abs() >= 0.7 * lm.variance_ugx.abs())
lm["offset_by_adjacent_month"] = lm.nxt | lm.prv
exc = lm[lm.is_exception].sort_values(["period", "abs_var"], ascending=[True, False])
exc[["fiscal_year", "period", "budget_line_id", "budget_line", "budget_ugx", "actual_ugx", "variance_ugx", "var_pct",
     "volume_ugx", "price_ugx", "timing_ugx", "main_driver", "offset_by_adjacent_month"]].to_csv(TABLES / "exception_list.csv", index=False)
cells = lm[(lm.fiscal_year == FY) & ((lm.budget_ugx > 0) | (lm.actual_ugx != 0))]
e = cells[cells.is_exception]
summary = {"fiscal_year": FY, "line_months_in_full_review": len(cells), "exceptions": len(e),
           "exceptions_per_month_avg": round(len(e) / 12, 1), "pct_of_line_months": round(len(e) / len(cells), 4),
           "share_of_gross_abs_variance": round(float(e.abs_var.sum() / cells.abs_var.sum()), 4),
           "share_of_overspend_in_list": round(float(e.variance_ugx.clip(lower=0).sum() / cells.variance_ugx.clip(lower=0).sum()), 4)}
pd.DataFrame([summary]).to_csv(TABLES / "exception_summary.csv", index=False)
print("flags offset by the adjacent month:", int(e.offset_by_adjacent_month.sum()), "of", len(e))
print("\nException rule: |var| >= UGX 1.0m and >= 10% of budget (line x month) ->", summary)
print(e.sort_values("abs_var", ascending=False)[["period", "budget_line", "variance_ugx", "main_driver"]].head(8).to_string(index=False))

# --- depot view -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
dep = ox[ox.fiscal_year == FY].groupby("depot_id")[["budget_ugx", "actual_ugx", "variance_ugx"]].sum().reset_index()
dep["variance_pct"] = dep.variance_ugx / dep.budget_ugx
dep.to_csv(TABLES / "opex_depot_variance_fy.csv", index=False)

# --- operating profit bridge (budget -> actual), all P&L lines ---------------------------------------------------------------------------------------------
def bridge(fy):
    d = v[v.fiscal_year == fy]
    rv, cg, op = d[d.section == "Revenue"], d[d.section == "Cost of sales"], d[d.section == "Operating expense"]
    b0 = rv.budget_ugx.sum() - cg.budget_ugx.sum() - op.budget_ugx.sum()
    a1 = rv.actual_ugx.sum() - cg.actual_ugx.sum() - op.actual_ugx.sum()
    steps = [("Budget operating profit", b0), ("Sales volume", rv.volume_ugx.sum()), ("Selling price / returns", rv.price_ugx.sum()),
             ("Cost of sales: volume", -cg.volume_ugx.sum()), ("Cost of sales: unit cost, freight, shrinkage", -cg.price_ugx.sum()),
             ("Opex: volume-driven", -op.volume_ugx.sum()), ("Opex: price / rate", -op.price_ugx.sum()), ("Opex: timing (nets to 0 in year)", -op.timing_ugx.sum()),
             ("Actual operating profit", a1)]
    assert abs(sum(s[1] for s in steps[:-1]) - a1) < 5, "bridge does not close"
    return pd.DataFrame(steps, columns=["step", "ugx"]).assign(fiscal_year=fy)
br = pd.concat([bridge(y) for y in (2024, 2025)]); br.to_csv(TABLES / "operating_profit_bridge.csv", index=False)
print("\nBridge FY%d (UGX m):" % FY); print(br[br.fiscal_year == FY].assign(m=lambda d: (d.ugx / 1e6).round(1))[["step", "m"]].to_string(index=False))

# --- figure 3: decomposition by quarter -------------------------------------------------------------------------------------------------------------------------------------------
f = qd[qd.quarter.str.startswith(str(FY))]
fig, ax = plt.subplots(figsize=(8.2, 4.6))
x = np.arange(4); pos = np.zeros(4); neg = np.zeros(4)
for col, name, colr in (("price_ugx", "Price / rate", P["primary"]), ("volume_ugx", "Volume", P["gold"]), ("timing_ugx", "Timing", P["accent"])):
    val = f[col].values / 1e6
    base = np.where(val >= 0, pos, neg)
    ax.bar(x, val, 0.55, bottom=base, color=colr, label=name)
    pos += np.where(val >= 0, val, 0); neg += np.where(val < 0, val, 0)
ax.plot(x, f.variance_ugx / 1e6, "k D", ms=7, label="Net variance")
for i, val in enumerate(f.variance_ugx / 1e6):
    ax.annotate(f"{val:+.1f}", (i, val), xytext=(14, -3), textcoords="offset points", fontsize=9, fontweight="bold")
ax.axhline(0, color="black", lw=.8); ax.set_xticks(x, [s[-2:] for s in f.quarter]); ax.set_ylabel("Actual minus budget, UGX million")
ax.set_title(f"What sits inside the FY{FY} opex variance, by quarter")
ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.1))
fig.savefig(FIGURES / "03_variance_by_quarter_decomposition.png"); plt.close(fig)

# --- figure 4: Pareto by line -------------------------------------------------------------------------------------------------------------------------------------------------------------
top = ln.head(10)
import textwrap
fig, ax = plt.subplots(figsize=(11, 5.2))
ax.bar(range(len(top)), top.variance_ugx / 1e6, color=[P["bad"] if x > 0 else P["good"] for x in top.variance_ugx])
ax.set_xticks(range(len(top)), ["\n".join(textwrap.wrap(t, 13)) for t in top.budget_line], fontsize=7.5)
ax.set_ylabel("FY actual minus budget, UGX million"); ax.axhline(0, color="black", lw=.8)
ax2 = ax.twinx(); ax2.plot(range(len(top)), top.cumulative_share * 100, color=P["primary"], marker="o"); ax2.set_ylim(0, 105)
ax2.set_ylabel("Cumulative share of line variance, %"); ax2.grid(False); ax2.spines["right"].set_visible(True)
ax.set_title(f"FY{FY}: a handful of lines carry most of the variance\n(red = overspend, green = underspend; line = running share)", fontsize=11)
fig.savefig(FIGURES / "04_line_variance_pareto.png"); plt.close(fig)

# --- figure 5: operating profit bridge -----------------------------------------------------------------------------------------------------------------------------------------------------
import textwrap
b = br[br.fiscal_year == FY].reset_index(drop=True)
fig, ax = plt.subplots(figsize=(10.5, 5.2))
run, tops = 0.0, []
for i, r in b.iterrows():
    val = r.ugx / 1e6
    if i in (0, len(b) - 1):
        ax.bar(i, val, color=P["primary"]); run = val if i == 0 else run
        ax.text(i, val + 5, f"{val:,.1f}", ha="center", fontsize=9, fontweight="bold"); tops.append(val)
    else:
        ax.bar(i, val, bottom=run, color=P["good"] if val >= 0 else P["bad"])
        top = max(run, run + val); tops.append(top)
        ax.text(i, top + 5, "0" if abs(val) < 0.05 else f"{val:+.1f}", ha="center", fontsize=9); run += val
ax.set_xticks(range(len(b)), ["\n".join(textwrap.wrap(t, 16)) for t in b.step], fontsize=7.5)
ax.set_ylim(550, max(tops) + 30); ax.set_ylabel("UGX million (axis starts at 550)")
ax.set_title(f"FY{FY} operating profit: from budget to actual (UGX m)")
fig.savefig(FIGURES / "05_operating_profit_bridge.png"); plt.close(fig)

# --- figure 6: line x quarter heat map (why a full-ledger review is wasteful) ------------------------------------------------------------------------------------
h = ox[ox.fiscal_year == FY].pivot_table(index="budget_line", columns="quarter", values="variance_ugx", aggfunc="sum").fillna(0) / 1e6
h = h.loc[ln.budget_line]
fig, ax = plt.subplots(figsize=(7.4, 7.2))
lim = np.abs(h.values).max()
im = ax.imshow(h.values, cmap="RdYlGn_r", vmin=-lim, vmax=lim, aspect="auto")
ax.set_xticks(range(4), [c[-2:] for c in h.columns]); ax.set_yticks(range(len(h)), h.index, fontsize=8)
for i in range(h.shape[0]):
    for j in range(h.shape[1]):
        ax.text(j, i, f"{h.values[i, j]:+.1f}", ha="center", va="center", fontsize=7.5)
ax.grid(False); ax.set_title(f"FY{FY} opex variance by line and quarter (UGX m; red = overspend)")
fig.colorbar(im, ax=ax, shrink=.6); fig.savefig(FIGURES / "06_variance_heatmap_line_by_quarter.png"); plt.close(fig)
