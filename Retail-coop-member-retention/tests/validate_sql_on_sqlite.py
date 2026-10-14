"""Cross-check the MySQL scripts in sql/ against the pandas results.

There is no MySQL server in the build environment, so this harness loads the same CSVs into an in-memory SQLite
database (which supports CTEs and window functions), registers small shims for the handful of MySQL functions
the scripts use (DATEDIFF, YEAR, MONTH, DATE_FORMAT, FLOOR, CEIL, GREATEST) and runs the .sql files unchanged
apart from stripping `USE` and rewriting CREATE OR REPLACE VIEW.  It proves the LOGIC reconciles with Python;
it is not a substitute for running the scripts on MySQL 8.

Run:  python tests/validate_sql_on_sqlite.py
"""
import math, re, sqlite3, sys
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from features import load_inputs, build_features  # noqa: E402

SQLR, PROC, TAB, TABLES = ROOT / "data" / "sql_ready", ROOT / "data" / "processed", ROOT / "tableau" / "exports", ROOT / "reports" / "tables"
d = lambda s: date.fromisoformat(str(s)[:10])

con = sqlite3.connect(":memory:")
con.create_function("DATEDIFF", 2, lambda a, b: None if a is None or b is None else (d(a) - d(b)).days)
con.create_function("YEAR", 1, lambda a: None if a is None else d(a).year)
con.create_function("MONTH", 1, lambda a: None if a is None else d(a).month)
con.create_function("DATE_FORMAT", 2, lambda a, f: None if a is None else d(a).strftime(f))
con.create_function("FLOOR", 1, lambda x: None if x is None else math.floor(x))
con.create_function("CEIL", 1, lambda x: None if x is None else math.ceil(x))
con.create_function("GREATEST", 2, lambda a, b: None if a is None or b is None else max(a, b))

for name in ["stores", "campaigns", "members", "transactions", "transaction_items"]:
    pd.read_csv(SQLR / f"{name}.csv", na_values=["\\N"], keep_default_na=False).to_sql(name, con, index=False)
con.execute("CREATE INDEX i1 ON transactions(member_id_valid, txn_date)")
con.execute("CREATE INDEX i2 ON transaction_items(transaction_id)")


def run(file):
    text = (ROOT / "sql" / file).read_text()
    text = re.sub(r"--.*", "", text)                              # drop comments
    text = re.sub(r"(?im)^\s*USE .*;", "", text)
    text = text.replace("CREATE OR REPLACE VIEW", "CREATE VIEW")
    out = []
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        if stmt.upper().startswith("CREATE VIEW"):
            con.execute("DROP VIEW IF EXISTS v_rfm_2025")
            con.execute(stmt); continue
        out.append(pd.read_sql_query(stmt, con))
    return out


results = []
def check(name, got, want, tol=0):
    ok = abs(got - want) <= tol
    results.append((name, got, want, ok))
    print(("PASS " if ok else "FAIL ") + f"{name}: sql={got} python={want}")


# ---- python-side truth ------------------------------------------------------
tx = pd.read_csv(PROC / "transactions_clean.csv", parse_dates=["txn_date"])
rfm = pd.read_csv(PROC / "rfm_members.csv")

# 02 data quality
q = run("02_data_quality_checks.sql")
check("02 orphan sales", int(q[0].iloc[0, 0]), int(tx.is_orphan.sum()))
check("02 anonymous sales", int(q[1].iloc[0, 0]), int(tx.is_anonymous.sum()))
check("02 members never purchased", int(q[2].iloc[0, 0]), int((rfm.segment == "Never purchased (2023-25)").sum()))
ct = pd.read_csv(TABLES / "crm_status_vs_recency.csv", index_col=0)
act = q[3].set_index("crm_status_raw").loc["Active"]
check("02 CRM Active & quiet>90d", int(act.quiet_over_90d), int(ct.loc["Active", ["Quiet 91-180d", "Quiet >180d"]].sum()))
check("02 baskets not reconciling", int(q[4].iloc[0, 0]), int(tx.reconcile_flag.sum()))
check("02 join after first purchase", int(q[5].iloc[0, 0]), 0)

# 03 gaps
q = run("03_purchase_gaps_lag.sql")
mem, vtx, items = load_inputs()
vtx = vtx.sort_values(["member_id", "txn_date", "transaction_id"])
gap = vtx.groupby("member_id").txn_date.diff().dt.days
check("03 purchases with a gap", int(q[0].purchases.sum()), int(gap.notna().sum()))
medg = gap.groupby(vtx.member_id).median().dropna()
last = vtx.groupby("member_id").txn_date.max()
silent = ((pd.Timestamp("2025-12-31") - last.loc[medg.index]).dt.days > 2 * medg.clip(lower=30)).sum()
check("03 members with gap history", int(q[1].members_with_gap_history.iloc[0]), int(len(medg)))
check("03 silent > 2x own median gap", int(q[1].silent_over_2x_own_gap.iloc[0]), int(silent))

# 04 RFM (NTILE vs pandas qcut-on-rank differ by at most a row at bin edges)
q = run("04_rfm_ntile.sql")
v = pd.read_sql_query("SELECT * FROM v_rfm_2025", con).merge(rfm[["member_id", "R", "F", "M"]], on="member_id")
check("04 members scored", len(v), int(rfm.R.notna().sum()))
for a, b in (("r_score", "R"), ("f_score", "F"), ("m_score", "M")):
    agree = (v[a] == v[b]).mean()
    check(f"04 {a} agreement >= 99.9%", int(agree >= 0.999), 1)

# 05 cohorts
q = run("05_cohort_retention.sql")
py = pd.read_csv(TAB / "cohort_retention.csv")
j = q[0].merge(py, left_on=["cohort_month", "k"], right_on=["cohort", "k"], suffixes=("_sql", "_py"))
check("05 cohort cells compared", int(len(j) > 300), 1)
check("05 max |retention diff| on shared cells <= 1e-4", int((j.retention_sql - j.retention_py).abs().max() <= 1e-4), 1)
avg = q[1].set_index("k").avg_retention
py_avg = pd.read_csv(TABLES / "cohort_avg_retention_by_month.csv", index_col=0).avg_retention
check("05 avg retention max abs diff <= 0.002", int((avg - py_avg).abs().max() <= 0.002), 1)

# 06 welcome offer
q = run("06_welcome_offer_test.sql").pop(0).set_index("grp")
w = pd.read_csv(TABLES / "welcome_offer_test.csv").iloc[0]
check("06 post members", int(q.loc["post (week-2 SMS offer)", "members"]), int(w.post_n))
check("06 pre (same months 2024) members", int(q.loc["pre: same months of 2024", "members"]), int(w.ref_n), tol=40)
check("06 post quiet pct", round(float(q.loc["post (week-2 SMS offer)", "pct_quiet_91_180"]), 1), round(w.post_quiet_rate * 100, 1), tol=0.1)
check("06 pre quiet pct", round(float(q.loc["pre: same months of 2024", "pct_quiet_91_180"]), 1), round(w.ref_quiet_rate * 100, 1), tol=1.0)

# 07 snapshot churn by tenure band (flat label)
q = run("07_churn_by_tenure_snapshot.sql")[0]
f = build_features(mem, vtx, items, "2025-09-30")
bins = [-0.01, 3, 6, 12, 24, 48, 1000]
f["band"] = pd.cut(f.tenure_months, bins, labels=range(1, 7)).astype(int)
py_band = f.groupby("band").agg(n=("member_id", "size"), churners=("churn_flat", "sum"))
check("07 active members", int(q.active_members.sum()), int(len(f)), tol=0)
check("07 churners", int(q.churners.sum()), int(f.churn_flat.sum()), tol=0)
q["band"] = q.tenure_band.str[0].astype(int)
mx = (q.set_index("band").churners - py_band.churners).abs().max()
check("07 max |churners| diff per band (join-null rows aside) <= 3", int(mx <= 3), 1)

bad = [r for r in results if not r[3]]
print(f"\n{len(results) - len(bad)}/{len(results)} checks passed")
sys.exit(1 if bad else 0)
