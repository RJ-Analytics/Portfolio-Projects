"""Cross-check the MySQL scripts in sql/ against the pandas results.

There is no MySQL server in the build environment, so this harness loads the same CSVs (data/sql_ready/) into an in-memory
SQLite database (which supports CTEs and window functions), registers tiny shims for the two MySQL functions the scripts use
that SQLite lacks (FLOOR, GREATEST), and runs sql/02 ... sql/06 unchanged apart from stripping `USE` and rewriting
CREATE OR REPLACE VIEW. It proves the LOGIC reconciles with Python; it is not a substitute for running the scripts on MySQL 8.
sql/01 (DDL + LOAD DATA) is MySQL-specific and is not executed here.

Run:  python tests/validate_sql_on_sqlite.py      (after python run_all.py)
"""
import math, re, sqlite3, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SQLR, TABLES, PROC = ROOT / "data" / "sql_ready", ROOT / "reports" / "tables", ROOT / "data" / "processed"

con = sqlite3.connect(":memory:")
con.create_function("FLOOR", 1, lambda x: None if x is None else math.floor(x))
con.create_function("GREATEST", 2, lambda a, b: None if a is None or b is None else max(a, b))
for name in ["depots", "budget_lines", "accounts", "gl_lines", "budget_monthly", "drivers"]:
    pd.read_csv(SQLR / f"{name}.csv", na_values=["\\N"], keep_default_na=False).to_sql(name, con, index=False)
con.execute("CREATE INDEX i1 ON gl_lines(period, depot_id, budget_line_id)")


def run(file):
    text = (ROOT / "sql" / file).read_text()
    text = re.sub(r"--.*", "", text)
    text = re.sub(r"(?im)^\s*USE .*;", "", text)
    out = []
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        m = re.match(r"(?is)CREATE OR REPLACE VIEW (\w+) AS", stmt)
        if m:
            con.execute(f"DROP VIEW IF EXISTS {m.group(1)}")
            con.execute(stmt.replace("CREATE OR REPLACE VIEW", "CREATE VIEW", 1))
            continue
        out.append(pd.read_sql_query(stmt, con))
    return out


results = []


def check(name, got, want, tol=0.0):
    ok = abs(float(got) - float(want)) <= tol
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + f"{name}: sql={got:,.4f} python={want:,.4f}")


# ---------------- python-side truth ---------------------------------------------------------------------------
gl = pd.read_csv(PROC / "gl_clean.csv")
fy = pd.read_csv(TABLES / "pnl_fy.csv").set_index("fiscal_year")
qt = pd.read_csv(TABLES / "pnl_quarterly.csv").set_index("quarter")
qv = pd.read_csv(TABLES / "opex_quarterly_variance.csv").set_index("quarter")
ln = pd.read_csv(TABLES / "opex_line_variance_fy.csv")
es = pd.read_csv(TABLES / "exception_summary.csv").iloc[0]
exc = pd.read_csv(TABLES / "exception_list.csv")
bt = pd.read_csv(TABLES / "forecast_backtest.csv")

# ---------------- 02 data-quality checks ----------------------------------------------------------------------
r = run("02_data_quality_checks.sql")
check("02 Q1 unbalanced journals", r[0].iloc[0, 0], 0)
check("02 Q2 journals missing contra", r[1].iloc[0, 0], gl[gl.flag_missing_contra].journal_id.nunique())
check("02 Q3 duplicate keys", r[2].iloc[0, 0], 0)
check("02 Q4 P&L lines without a budget line", r[3].iloc[0, 0], 0)
pnl_gl = gl[gl.report_section.isin(["Revenue", "Cost of sales", "Operating expense"])]
bud = pd.read_csv(PROC / "budget_clean.csv")
bk = bud[["fiscal_year", "depot_id", "budget_line_id"]].drop_duplicates()
ak = pnl_gl[["fiscal_year", "depot_id", "budget_line_id"]].drop_duplicates()
never = bk.merge(ak, how="left", indicator=True).query("_merge == 'left_only'")
check("02 Q5 budgeted line-depots never posted", r[4].iloc[0, 0], len(never))
rc = gl[gl.reclass_method.notna()].groupby("reclass_method").size()
got = r[5].set_index("reclass_method").lines
for k in rc.index: check(f"02 Q6 reclass lines '{k}'", got[k], rc[k])
check("02 Q7 unallocated-depot lines", r[6].set_index("depot_method").lines["unallocated"], (gl.depot_method == "unallocated").sum())
check("02 Q8 period-shifted lines", r[7].iloc[0, 0], gl.flag_period_shift.sum())
check("02 Q9 suspense parked in sundry", r[8].iloc[0, 0], (gl.reclass_method == "suspense_default").sum())

# ---------------- 03 actual vs budget ----------------------------------------------------------------------------
r = run("03_actual_vs_budget.sql")
q = r[0].set_index(["fiscal_year", "quarter_no"])
check("03 A operating margin 2025 Q4", q.loc[(2025, 4), "operating_margin"], qt.loc["2025 Q4", "actual_operating_margin"], 1e-9)
check("03 A operating margin 2024 Q1", q.loc[(2024, 1), "operating_margin"], qt.loc["2024 Q1", "actual_operating_margin"], 1e-9)
check("03 A revenue 2025 Q3 (UGX)", q.loc[(2025, 3), "revenue_ugx"], fy.loc[2025, "actual_revenue"] * 0 + qt.loc["2025 Q3", "actual_revenue"], 1)
b = r[1].set_index("fiscal_year")
check("03 B FY2025 opex actual (UGX)", b.loc[2025, "opex_actual"], fy.loc[2025, "actual_opex"], 1)
check("03 B FY2025 opex budget (UGX)", b.loc[2025, "opex_budget"], fy.loc[2025, "budget_opex"], 1)
check("03 B FY2025 opex variance %", b.loc[2025, "opex_variance_pct"], fy.loc[2025, "opex_variance_pct"], 1e-9)

# ---------------- 04 decomposition --------------------------------------------------------------------------------
r = run("04_variance_decomposition.sql")
d = r[0].set_index(["fiscal_year", "quarter_no"])
for qn in (1, 2, 3, 4):
    for col, pc in (("volume", "volume_ugx"), ("price_rate", "price_ugx"), ("timing", "timing_ugx")):
        check(f"04 A 2025 Q{qn} {col} (UGX)", d.loc[(2025, qn), col], qv.loc[f"2025 Q{qn}", pc], 1)
rk = r[1]
check("04 B top line variance (UGX)", rk.iloc[0].variance, ln.iloc[0].variance_ugx, 1)
check("04 B cumulative share at rank 4", rk.iloc[3].cumulative_share, ln.iloc[3].cumulative_share, 1e-9)
check("04 B FY volume total (UGX)", rk.volume.sum(), ln.volume_ugx.sum(), 1)

# ---------------- 05 exceptions ----------------------------------------------------------------------------------------
r = run("05_exception_list.sql")
e25 = exc[exc.fiscal_year == 2025]
check("05 exceptions in 2025", len(r[0]), len(e25))
check("05 exceptions offset by adjacent month", r[0].offset_by_adjacent_month.sum(), e25.offset_by_adjacent_month.sum())
check("05 line-months in full review", r[1].iloc[0].line_months_in_full_review, es.line_months_in_full_review)
check("05 share of gross absolute variance", r[1].iloc[0].share_of_gross_abs_variance, es.share_of_gross_abs_variance, 1e-4)

# ---------------- 06 rolling forecast ------------------------------------------------------------------------------------------
r = run("06_rolling_forecast.sql")
row = bt[bt.cutoff == "end of month 9"].iloc[0]
tot = r[1].iloc[0]
check("06 FY actual (UGX)", tot.fy_actual_total, row.fy_actual, 1)
check("06 FY static forecast at cut-off 9 (UGX)", tot.fy_static_total, row.fy_static_forecast, 1)
check("06 FY rolling forecast at cut-off 9 (UGX)", tot.fy_rolling_total, row.fy_rolling_forecast, 1)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
