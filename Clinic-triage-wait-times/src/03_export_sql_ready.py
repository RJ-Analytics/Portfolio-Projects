"""Step 3 - write MySQL-loadable CSVs (NULL as \\N) into data/sql_ready/ for sql/01_schema_and_load.sql."""
import pandas as pd
from config import PROCESSED, SQL_READY

v = pd.read_csv(PROCESSED / "visits_clean.csv"); d = pd.read_csv(PROCESSED / "daily_staffing.csv")
v = v.merge(d[["date", "doctors"]], on="date")
v["left_before_seen"] = v.left_before_seen.astype(int); v["post"] = v.post.astype(int); v["type_inferred"] = v.type_inferred.astype(int)
cols = ["visit_id", "date", "week", "dow", "post", "arrival_type", "triage_cat", "age_group", "sex", "reason", "arrival_min", "seen_min", "wait_min",
        "left_before_seen", "time_to_leave_min", "type_inferred", "doctors"]
v[cols].rename(columns={"date": "visit_date"}).to_csv(SQL_READY / "visits.csv", index=False, na_rep="\\N")
d.assign(doctors_filled=d.doctors_filled.astype(int))[["date", "doctors", "doctors_filled", "visits"]].rename(columns={"date": "visit_date"}).to_csv(SQL_READY / "daily_staffing.csv", index=False, na_rep="\\N")
print(f"visits {len(v):,} rows, daily_staffing {len(d):,} rows")
