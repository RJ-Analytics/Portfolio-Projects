"""Cross-check sql/02-06 against the pandas results (no MySQL server in the build environment).
Loads data/sql_ready/*.csv into in-memory SQLite (CTEs and window functions work there), registers shims for FLOOR and DATEDIFF, and
runs the scripts unchanged apart from stripping USE and rewriting CREATE OR REPLACE VIEW. Proves the logic reconciles with Python;
run the scripts on MySQL 8 to confirm in your environment. sql/01 (DDL + LOAD DATA) is MySQL-specific and not executed.
Run:  python tests/validate_sql_on_sqlite.py   (after python run_all.py)
"""
import math, re, sqlite3, sys
from datetime import date
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
con = sqlite3.connect(":memory:")
con.create_function("FLOOR", 1, lambda x: None if x is None else math.floor(x))
con.create_function("DATEDIFF", 2, lambda a, b: (date.fromisoformat(a) - date.fromisoformat(b)).days)
for t in ("visits", "daily_staffing"):
    pd.read_csv(ROOT / "data" / "sql_ready" / f"{t}.csv", na_values=["\\N"], keep_default_na=False).to_sql(t, con, index=False)


def run(f):
    text = re.sub(r"--.*", "", (ROOT / "sql" / f).read_text()); text = re.sub(r"(?im)^\s*USE .*;", "", text); out = []
    for s in [x.strip() for x in text.split(";") if x.strip()]:
        m = re.match(r"(?is)CREATE OR REPLACE VIEW (\w+) AS", s)
        if m: con.execute(f"DROP VIEW IF EXISTS {m.group(1)}"); con.execute(s.replace("CREATE OR REPLACE VIEW", "CREATE VIEW", 1)); continue
        out.append(pd.read_sql_query(s, con))
    return out


res = []
def check(name, a, b, tol=1e-6):
    ok = abs(float(a) - float(b)) <= tol; res.append(ok); print(("PASS " if ok else "FAIL ") + f"{name}: sql={float(a):.4f} python={float(b):.4f}")


w = pd.read_csv(ROOT / "data" / "processed" / "weekly_metrics.csv"); v = pd.read_csv(ROOT / "data" / "processed" / "visits_clean.csv"); s = v[v.wait_min.notna()]
d = pd.read_csv(ROOT / "data" / "processed" / "daily_staffing.csv")
r = run("02_data_quality_checks.sql")
check("02 Q1 weeks with 5-6 open days", r[0].iloc[0, 0], 39); check("02 Q2 wait/seen mismatch", r[1].iloc[0, 0], 0); check("02 Q3 implausible waits", r[2].iloc[0, 0], 0)
check("02 Q4 smallest week-type cell", r[3].iloc[0, 0], min(w.n_seen_booked.min(), w.n_seen_walkin.min())); check("02 Q5 category before rule", r[4].iloc[0, 0], 0)
check("02 Q6 days without staffing", r[5].iloc[0, 0], 0); check("02 Q7 type inferred", r[6].iloc[0, 0], v.type_inferred.sum()); check("02 Q7 roster filled", r[6].iloc[0, 1], d.doctors_filled.sum())
check("02 Q8 daily count mismatch", r[7].iloc[0, 0], 0)

r = run("03_weekly_medians.sql"); a = r[0].set_index("week").sort_index(); w = w.set_index("week")
for sql_c, py_c in (("median_booked", "median_booked"), ("median_walkin", "median_walkin"), ("median_all", "median_pooled")):
    check(f"03 weekly {sql_c}: max abs difference over 39 weeks", (a[sql_c] - w[py_c]).abs().max(), 0)
check("03 n_booked sum", a.n_booked.sum(), w.n_seen_booked.sum())

r = run("04_before_after.sql"); A = r[0].set_index(["post", "arrival_type"]).median_wait_min
py = s.groupby(["post", "arrival_type"]).wait_min.median()
for k in py.index: check(f"04 A median wait post={k[0]} {k[1]}", A[(int(k[0]), k[1])] if (int(k[0]), k[1]) in A.index else A[(k[0], k[1])], py[k])
B = r[1].set_index(["post", "arrival_type"]); pyb = v.groupby(["post", "arrival_type"]).left_before_seen.mean()
for k in pyb.index: check(f"04 B left-unseen rate post={k[0]} {k[1]}", B.left_unseen_rate[(int(k[0]), k[1])], pyb[k], 1e-9)
rep = pd.read_csv(ROOT / "data" / "raw" / "clinic_monthly_report.csv"); C = r[2][r[2].month < "2025-11"]
check("04 C months replicated", len(C), len(rep)); check("04 C max |pooled average - clinic report| (min)", (C.pooled_average_wait.values - rep.Average_Wait_Min.values).__abs__().max(), 0, 0.06)
check("04 D fast-track share of booked", r[3].iloc[0, 0], (v[(v.post == 1) & (v.arrival_type == "Booked")].triage_cat == "Fast-track").mean(), 1e-9)

r = run("05_attendance_and_staffing.sql"); L = r[0].set_index("week")
check("05 A visits per doctor-day, max abs diff", (L.visits_per_doctor_day - w.visits_per_doctor_day).abs().max(), 0, 1e-3)
check("05 A 4-week moving average at week 10", L.visits_4wk_avg[10], w.visits.loc[7:10].mean(), 1e-9)
check("05 B average weekly visits, weeks 24-33", r[1].set_index("phase").avg_weekly_visits["3 weeks 24-33"], w.visits.loc[24:33].mean(), 1e-9)

r = run("06_dashboard_extract.sql"); D = r[0].set_index("week")
check("06 dashboard rows", len(D), 39); check("06 median_booked max abs diff", (D.median_booked - w.median_booked).abs().max(), 0)
print(f"\n{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)
