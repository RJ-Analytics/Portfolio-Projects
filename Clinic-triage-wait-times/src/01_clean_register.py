"""Step 1 - clean the clinic's visit register into one row per visit with correct waits.

Input : data/raw/visit_register.csv, clinic_changes_log.csv
Output: data/processed/visits_clean.csv ; reports/cleaning_log_register.csv ; reports/figures/01_wait_distribution_before_after_cleaning.png
Wait = minutes from arrival to being seen by the doctor. Patients who left before being seen have no wait: they are kept and flagged
(left_before_seen) because dropping them hides the worst waits.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import RAW, PROCESSED, REPORTS, FIGURES, STUDY_START, STUDY_END, MAX_PLAUSIBLE_WAIT, SWAP_LIMIT
from utils import parse_dates, parse_minutes, Log
import plot_style as ps

ps.setup(); P = ps.PALETTE; log = Log()
r = pd.read_csv(RAW / "visit_register.csv", dtype=str, keep_default_na=False).apply(lambda c: c.str.strip())
log.note("read", "rows in the register export", len(r))
# 1. test records and duplicates
t = r.Patient_Ref.str.upper().str.startswith("TEST"); log.note("test", "test records removed (Patient_Ref begins TEST)", t.sum()); r = r[~t]
n = r.duplicated("Visit_ID").sum(); assert r.duplicated().sum() == n, "same Visit_ID with different content"
r = r.drop_duplicates("Visit_ID").reset_index(drop=True); log.note("dedupe", "duplicate rows (double registration, same Visit_ID and content) dropped", n)
# 2. dates: three layouts; a few rows carry the wrong year
d = parse_dates(r.Visit_Date); assert d.notna().all(), "unparsed date"
log.note("dates", "rows in the d-Mon-yyyy layout", r.Visit_Date.str.match(r"^\d{1,2}-[A-Za-z]{3}-\d{4}$").sum())
lo, hi = pd.Timestamp(STUDY_START), pd.Timestamp(STUDY_END)
out = (d < lo) | (d > hi); r["date_fixed"] = False
for i in r.index[out]:
    fixed = d[i].replace(year=2025)
    prev = d[:i][~out[:i]].iloc[-1]; nxt = d[i + 1:][~out[i + 1:]].iloc[0]      # Visit_IDs run in time order
    assert prev <= fixed <= nxt, f"year fix for {r.Visit_ID[i]} does not fit its neighbours"
    d[i] = fixed; r.at[i, "date_fixed"] = True
log.note("dates", "rows typed with the wrong year (2024); year corrected and checked against neighbouring Visit_IDs", out.sum())
r["date"] = d
# 3. times
for c in ("Arrival_Time", "Appt_Time", "Triage_Start", "Seen_By_Doctor", "Left_Clinic"): r[c + "_min"] = parse_minutes(r[c])
log.note("times", "rows with 12-hour AM/PM times (after the register software update)", r.Arrival_Time.str.contains("M$", case=False).sum())
r["arr"], r["seen"], r["left"] = r.Arrival_Time_min, r.Seen_By_Doctor_min, r.Left_Clinic_min
w = r.seen - r.arr
# swapped arrival/seen: negative wait small enough to be a real wait with the two fields exchanged
sw = (w < 0) & (w >= -SWAP_LIMIT)
r.loc[sw, ["arr", "seen"]] = r.loc[sw, ["seen", "arr"]].values
log.note("swap", "arrival and seen times entered in the wrong boxes: swapped back", sw.sum())
w = r.seen - r.arr
# AM/PM flipped on the consult start: 12 hours too early; adding 12 hours must give a plausible wait
fl = (w < -SWAP_LIMIT) & (w + 720 >= 0) & (w + 720 <= MAX_PLAUSIBLE_WAIT)
r.loc[fl, "seen"] += 720; log.note("ampm", "consult start recorded as AM instead of PM: +12 hours", fl.sum())
r["wait_min"] = r.seen - r.arr
bad = r.wait_min.notna() & ((r.wait_min < 0) | (r.wait_min > MAX_PLAUSIBLE_WAIT)); assert bad.sum() == 0, f"{bad.sum()} implausible waits remain"
# 4. arrival type
lab = {"booked": "Booked", "appt": "Booked", "appointment": "Booked", "walk-in": "Walk-in", "walk in": "Walk-in", "walkin": "Walk-in"}
r["arrival_type"] = r.Arrival_Type.str.lower().map(lab)
blank = r.arrival_type.isna(); log.note("type", "rows with no arrival type", blank.sum())
inferred_b = blank & (r.Appt_Time_min.notna() | (r.Triage_Cat == "Fast-track")); r.loc[inferred_b, "arrival_type"] = "Booked"
# a blank-type row with no appointment time is a walk-in far more often than not (booked patients whose appointment time was also lost are ~4% of such rows)
r["type_inferred"] = blank
unk = r.arrival_type.isna(); r.loc[unk, "arrival_type"] = "Walk-in"
log.note("type", "  no appointment time and no tag: set to Walk-in (about 96% likely right; flagged type_inferred)", unk.sum())
# 5. outcome
oc = r.Outcome.str.lower().map({"seen": "Seen", "lwbs": "Left before seen", "left before seen": "Left before seen"})
derived = np.where(r.seen.isna(), "Left before seen", "Seen")
log.note("outcome", "rows with a blank outcome, derived from whether a consult time exists", oc.isna().sum())
r["outcome"] = oc.fillna(pd.Series(derived, index=r.index))
chk = (r.outcome == "Seen") != r.seen.notna(); log.note("outcome", "rows where outcome and consult time disagree (should be 0)", chk.sum()); assert chk.sum() == 0
r["left_before_seen"] = r.outcome == "Left before seen"
r["time_to_leave_min"] = np.where(r.left_before_seen, r.left - r.arr, np.nan)
# 6. descriptors
ag = r.Age_Group.str.replace("–", "-").str.replace(" ", "").str.lower().map({"<5": "<5", "under5": "<5", "0-4": "<5", "5-14": "5-14", "05-14": "5-14", "15-49": "15-49", "50+": "50+", "50and over": "50+", "50andover": "50+"})
assert ag.notna().all(); r["age_group"] = ag; r["sex"] = r.Sex.replace("", "Unknown")
log.note("labels", "age-group spellings collapsed to 4 groups", r.Age_Group.nunique())
r["triage_cat"] = r.Triage_Cat.replace("", "Not recorded")
# 7. study week
r["week"] = ((r.date - lo).dt.days // 7 + 1).astype(int); r["dow"] = r.date.dt.dayofweek
assert r.week.between(1, 39).all()
r["post"] = r.date >= pd.Timestamp(pd.read_csv(RAW / "clinic_changes_log.csv").pipe(lambda x: parse_dates(x.Date[x.Change == "New triage rule"]).iloc[0]))
log.note("weeks", "study weeks (Monday start) from 1 to %d; first post-change week is %d" % (r.week.max(), r.week[r.post].min()), r.week.nunique())
cols = ["Visit_ID", "date", "week", "dow", "post", "arrival_type", "triage_cat", "age_group", "sex", "Reason", "Outcome", "arr", "seen", "left", "wait_min", "left_before_seen", "time_to_leave_min", "date_fixed", "type_inferred"]
v = r[cols].rename(columns={"Visit_ID": "visit_id", "Reason": "reason", "Outcome": "outcome_raw", "arr": "arrival_min", "seen": "seen_min", "left": "left_min"})
v["outcome"] = np.where(v.left_before_seen, "Left before seen", "Seen"); v = v.drop(columns="outcome_raw")
v.to_csv(PROCESSED / "visits_clean.csv", index=False); log.note("output", "clean visits written", len(v)); log.save(REPORTS / "cleaning_log_register.csv")

fig, ax = plt.subplots(figsize=(8, 3.8)); s = v[v.wait_min.notna()]
ax.hist(s.wait_min, bins=np.arange(0, 330, 10), color=P["primary"]); ax.set_xlabel("Wait before the doctor, minutes"); ax.set_ylabel("Visits"); ax.set_title(f"Cleaned waits: {len(s):,} seen visits (median {s.wait_min.median():.0f} min)")
fig.savefig(FIGURES / "01_wait_distribution.png"); plt.close(fig)
