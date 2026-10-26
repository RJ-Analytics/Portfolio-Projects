"""Step 2 - build the weekly metrics table (attendance, staffing, medians) and check it against the clinic's own monthly report.

Input : data/processed/visits_clean.csv, data/raw/staff_roster.csv, clinic_monthly_report.csv
Output: data/processed/weekly_metrics.csv, daily_staffing.csv ; reports/tables/monthly_reconciliation.csv ; reports/cleaning_log_weekly.csv
        figures 02_attendance_and_mix.png, 03_clinic_report_vs_split.png
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import RAW, PROCESSED, TABLES, FIGURES, REPORTS, STUDY_START
from utils import parse_dates, Log
import plot_style as ps

ps.setup(); P = ps.PALETTE; log = Log()
v = pd.read_csv(PROCESSED / "visits_clean.csv", parse_dates=["date"]); seen = v[v.wait_min.notna()]
# --- staffing: doctors on duty per open day --------------------------------------------------------------------------------------------
ros = pd.read_csv(RAW / "staff_roster.csv", dtype=str); ros["date"] = parse_dates(ros.Date); assert ros.date.notna().all()
ros["doctors"] = ros.Doctors_On_Duty.astype(int); ros = ros[["date", "doctors"]]
days = v.groupby("date", as_index=False).size().rename(columns={"size": "visits"})
d = days.merge(ros, how="left", on="date"); d["doctors_filled"] = d.doctors.isna()
third = pd.Timestamp(pd.read_csv(RAW / "clinic_changes_log.csv").pipe(lambda x: parse_dates(x.Date[x.Change == "Third doctor on Wednesdays"]).iloc[0]))
d["dow"] = d.date.dt.dayofweek; d["regime"] = np.where((d.dow == 2) & (d.date >= third), "wed_3rd_doctor", "normal")
mode = d.dropna(subset=["doctors"]).groupby(["dow", "regime"]).doctors.agg(lambda s: s.mode().iloc[0])
miss = d.doctors.isna(); log.note("roster", "open days with visits but no roster row", miss.sum())
d.loc[miss, "doctors"] = [mode[(a, b)] for a, b in zip(d.dow[miss], d.regime[miss])]
log.note("roster", "  filled with the usual number for that weekday and staffing period (flagged doctors_filled)", miss.sum())
closed = pd.bdate_range(STUDY_START, "2025-10-31").difference(d.date); log.note("calendar", "weekdays with no visits (clinic closed)", len(closed))
d.to_csv(PROCESSED / "daily_staffing.csv", index=False)
v = v.merge(d[["date", "doctors"]], on="date")

# --- weekly table ---------------------------------------------------------------------------------------------------------------------------------
wk = d.assign(week=((d.date - pd.Timestamp(STUDY_START)).dt.days // 7 + 1)).groupby("week").agg(open_days=("date", "size"), doctor_days=("doctors", "sum")).reset_index()
a = v.groupby("week").agg(visits=("visit_id", "size"), left_before_seen=("left_before_seen", "sum")).reset_index()
b = v.pivot_table(index="week", columns="arrival_type", values="visit_id", aggfunc="count").rename(columns={"Booked": "visits_booked", "Walk-in": "visits_walkin"}).reset_index()
m_b = seen[seen.arrival_type == "Booked"].groupby("week").wait_min.agg(median_booked="median", n_seen_booked="size")
m_w = seen[seen.arrival_type == "Walk-in"].groupby("week").wait_min.agg(median_walkin="median", n_seen_walkin="size")
m_p = seen.groupby("week").wait_min.agg(median_pooled="median", mean_pooled="mean")
w = wk.merge(a, on="week").merge(b, on="week").merge(m_b, on="week").merge(m_w, on="week").merge(m_p, on="week")
w["post"] = (w.week >= 19).astype(int); w["visits_per_doctor_day"] = w.visits / w.doctor_days; w["visits_per_open_day"] = w.visits / w.open_days
w["share_walkin"] = w.visits_walkin / w.visits; w["lwbs_rate"] = w.left_before_seen / w.visits
w["week_start"] = (pd.Timestamp(STUDY_START) + pd.to_timedelta((w.week - 1) * 7, unit="D")).dt.strftime("%Y-%m-%d")
w.round(4).to_csv(PROCESSED / "weekly_metrics.csv", index=False)
log.note("weekly", "study weeks built (all complete: Monday to Saturday)", len(w))
ft = v[(v.post) & (v.arrival_type == "Booked")].triage_cat.value_counts(normalize=True)
log.note("weekly", "share of post-change booked visits tagged Fast-track (per mille)", round(1000 * ft.get("Fast-track", 0)))

# --- reconciliation with the clinic's own monthly report ---------------------------------------------------------------------------------------------------
rep = pd.read_csv(RAW / "clinic_monthly_report.csv"); rep["month"] = pd.to_datetime(rep.Month, format="%b-%y").dt.to_period("M")
mine = seen.assign(month=seen.date.dt.to_period("M")).groupby("month").wait_min.agg(visits="size", mean_wait="mean").reset_index()
rc = rep.merge(mine, on="month"); rc["diff_min"] = rc.mean_wait - rc.Average_Wait_Min
rc[["Month", "Visits", "visits", "Average_Wait_Min", "mean_wait", "diff_min"]].round(2).to_csv(TABLES / "monthly_reconciliation.csv", index=False)
log.note("reconcile", "months compared with the clinic report (max abs difference in average wait, tenths of a minute)", round(10 * rc.diff_min.abs().max()))
assert rc.diff_min.abs().max() < 0.6, "cleaned data do not reproduce the clinic's own monthly figures"; log.save(REPORTS / "cleaning_log_weekly.csv")

# --- figures --------------------------------------------------------------------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9, 4.2))
ax.stackplot(w.week, w.visits_booked, w.visits_walkin, labels=["Booked", "Walk-in"], colors=[P["primary"], P["accent"]], alpha=.85)
ax.axvline(18.5, color="black", ls="--"); ax.text(18.7, ax.get_ylim()[1] * .93, "new triage rule", fontsize=8)
ax.set_xlabel("Study week"); ax.set_ylabel("Visits per week"); ax.set_title("Attendance fell from week 24, mostly among booked patients"); ax.legend(frameon=False, loc="lower left")
fig.savefig(FIGURES / "02_attendance_and_mix.png"); plt.close(fig)
fig, ax = plt.subplots(figsize=(9, 4.2)); x = rc.month.astype(str)
ax.plot(x, rc.Average_Wait_Min, marker="o", color=P["grey"], lw=2.4, label="Clinic's report: average wait, all patients")
mw = seen.assign(month=seen.date.dt.to_period("M").astype(str)).groupby(["month", "arrival_type"]).wait_min.median().unstack()
ax.plot(mw.index, mw["Booked"], marker="o", color=P["primary"], label="Median wait, booked"); ax.plot(mw.index, mw["Walk-in"], marker="o", color=P["accent"], label="Median wait, walk-in")
ax.set_ylabel("Minutes"); ax.set_title("One pooled number hides two different stories"); ax.legend(frameon=False, fontsize=8)
fig.savefig(FIGURES / "03_clinic_report_vs_split.png"); plt.close(fig)
print(w[["week", "visits", "visits_per_doctor_day", "median_booked", "median_walkin", "lwbs_rate"]].round(2).iloc[[0, 5, 14, 17, 18, 23, 30, 38]].to_string(index=False))
