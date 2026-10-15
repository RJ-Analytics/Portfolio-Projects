"""Step 6 - roll the forecast forward from actuals and back-test it against the budget.

Rule, applied per budget line (all depots together) at a cut-off month c:
  * Fixed and variable lines : forecast for the remaining months = remaining budget x (actual / budget over the last 3 months)
  * Lump-sum / phased lines  : timing differences are assumed to wash out, so full-year forecast = max(full-year budget, YTD actual)
                               and what is left is spread over the remaining months on the budget phasing
The 'static' comparison simply carries the budget forward: YTD actual + remaining budget.

Input : data/processed/pnl_monthly.csv
Output: reports/tables/forecast_backtest.csv, forecast_by_line_cutoff_sep.csv, figure 07
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import PROCESSED, TABLES, FIGURES, FOCUS_YEAR
import plot_style as ps

ps.setup(); P = ps.PALETTE
pnl = pd.read_csv(PROCESSED / "pnl_monthly.csv")
ox = pnl[(pnl.section == "Operating expense") & (pnl.fiscal_year == FOCUS_YEAR)]
lm = ox.groupby(["budget_line_id", "budget_line", "timing_eligible", "month_no"], as_index=False)[["budget_ugx", "actual_ugx"]].sum()


def forecast(cut):
    rows = []
    for (lid, name, te), g in lm.groupby(["budget_line_id", "budget_line", "timing_eligible"]):
        g = g.set_index("month_no")[["budget_ugx", "actual_ugx"]].reindex(range(1, 13), fill_value=0.0)
        ytd_a, ytd_b = g.actual_ugx[:cut].sum(), g.budget_ugx[:cut].sum()
        fy_b, rem_b = g.budget_ugx.sum(), g.budget_ugx[cut:].sum()
        rem = g.budget_ugx[cut:]
        if te == "Y":
            fc_fy = max(fy_b, ytd_a)
            fut = (fc_fy - ytd_a) * rem / rem_b if rem_b > 0 else rem * 0
        else:
            a3, b3 = g.actual_ugx[cut - 3:cut].sum(), g.budget_ugx[cut - 3:cut].sum()
            r = a3 / b3 if b3 > 0 else 1.0
            fut = rem * r
        rows.append({"budget_line_id": lid, "budget_line": name, "cutoff_month": cut, "ytd_actual": ytd_a, "fy_budget": fy_b,
                     "fy_static": ytd_a + rem_b, "fy_rolling": ytd_a + fut.sum(), "fy_actual": g.actual_ugx.sum(),
                     "next_q_actual": g.actual_ugx[cut:cut + 3].sum(), "next_q_budget": g.budget_ugx[cut:cut + 3].sum(),
                     "next_q_rolling": fut.iloc[:3].sum()})
    return pd.DataFrame(rows)


res, lines = [], []
for cut in (3, 6, 9):
    f = forecast(cut); lines.append(f)
    t = f[["fy_budget", "fy_static", "fy_rolling", "fy_actual", "next_q_actual", "next_q_budget", "next_q_rolling"]].sum()
    mape = lambda col: (abs(f[col] - f.fy_actual) / f.fy_actual).mean()
    wmape = lambda col: abs(f[col] - f.fy_actual).sum() / f.fy_actual.sum()
    res.append({"cutoff": f"end of month {cut}", "fy_actual": t.fy_actual,
                "fy_static_forecast": t.fy_static, "fy_rolling_forecast": t.fy_rolling,
                "fy_static_error_pct": t.fy_static / t.fy_actual - 1, "fy_rolling_error_pct": t.fy_rolling / t.fy_actual - 1,
                "line_wape_static": wmape("fy_static"), "line_wape_rolling": wmape("fy_rolling"),
                "next_q_budget_error_pct": t.next_q_budget / t.next_q_actual - 1, "next_q_rolling_error_pct": t.next_q_rolling / t.next_q_actual - 1})
bt = pd.DataFrame(res); bt.to_csv(TABLES / "forecast_backtest.csv", index=False)
lines[2].to_csv(TABLES / "forecast_by_line_cutoff_sep.csv", index=False)
pd.set_option("display.width", 220)
print(bt.round(4).to_string(index=False))

fig, axs = plt.subplots(1, 2, figsize=(10, 4.2))
x = np.arange(3); w = .36
for ax, (a, b, ttl) in zip(axs, [("fy_static_error_pct", "fy_rolling_error_pct", "Full-year opex forecast error"),
                                  ("next_q_budget_error_pct", "next_q_rolling_error_pct", "Next-quarter opex forecast error")]):
    ax.bar(x - w / 2, bt[a] * 100, w, color=P["grey"], label="Static (carry the budget)")
    ax.bar(x + w / 2, bt[b] * 100, w, color=P["primary"], label="Rolled forward from actuals")
    ax.axhline(0, color="black", lw=.8); ax.set_xticks(x, ["After Q1", "After Q2", "After Q3"]); ax.set_title(ttl); ax.set_ylabel("Forecast vs actual, %")
axs[0].legend(frameon=False, fontsize=8)
fig.suptitle(f"FY{FOCUS_YEAR} back-test: forecast made at quarter-end vs what happened", fontweight="bold", y=1.02)
fig.savefig(FIGURES / "07_forecast_backtest.png"); plt.close(fig)
