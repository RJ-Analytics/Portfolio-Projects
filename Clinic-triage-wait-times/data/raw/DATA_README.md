# Raw data guide

**Everything here is simulated.** The clinic is fictional: a community clinic with a Monday-to-Saturday outpatient service, two doctors on most days, and
a booking system. The records were generated from a queue simulation (patients arrive, wait for a free doctor, are seen) so that waits respond to how busy
the clinic is, as they do in life. They contain no real person. The window is 39 weeks: Monday 3 Feb 2025 to Saturday 1 Nov 2025 (about nine months).
A new triage rule starts on Monday 9 June 2025 (week 19): booked patients with routine needs are fast-tracked to the first free doctor.

| File | What it is | Rows | Layout and problems |
|---|---|---|---|
| `visit_register.csv` | One row per visit from the reception register | 18,595 | Dates in three layouts (`dd/mm/yyyy` before the register upgrade on 14 Apr, `yyyy-mm-dd` after, plus 30 `d-Mon-yyyy`); times 24-hour before the upgrade and `h:mm AM/PM` after; 60 duplicate rows; 15 test records (`TEST..`); 40 rows with arrival and consult times typed into each other's box; 25 consult times with AM instead of PM; 12 dates with the wrong year; arrival type spelled 4 ways and blank on 370 rows; 323 booked visits with no appointment time; outcome blank on 185 rows; age group spelled 12 ways |
| `staff_roster.csv` | Doctors, nurses and clinical officers on duty per day | 219 | Dates in two layouts; 10 open days missing |
| `clinic_changes_log.csv` | What changed and when | 4 | Dates in three layouts. Includes the triage rule (9 Jun) and a third doctor on Wednesdays from 13 Aug: a second change that also shortens waits |
| `clinic_monthly_report.csv` | The clinic's own monthly figures: visits and **one pooled average wait for all patients** | 9 | Feb-Oct 2025 |

## Fields in the register
`Visit_ID` (time-ordered), `Patient_Ref` (anonymous), `Visit_Date`, `Arrival_Time`, `Appt_Time` (booked only), `Triage_Start`, `Seen_By_Doctor` (blank if the
patient left first), `Left_Clinic`, `Arrival_Type` (Booked / Walk-in), `Triage_Cat` (Urgent / Fast-track / Standard; **only recorded after the new rule**),
`Age_Group`, `Sex`, `Reason`, `Outcome` (Seen / Left before seen), `Doctor_ID`.
**Wait = Seen_By_Doctor minus Arrival_Time** (minutes). Patients who left before being seen have no wait.

## Problems you are expected to find (checklist)
1. Three date layouts and two clock layouts in one file (a software upgrade mid-study).
2. Duplicate and test records.
3. Times typed in the wrong box (negative waits) and AM/PM errors (waits of about -700 minutes).
4. A date with the wrong year, fixable from the neighbouring visit numbers.
5. Blank or inconsistent labels (arrival type, outcome, age group).
6. **Patients who left unseen**: dropping them hides the worst waits.
7. A second change in the same period (staffing) and a seasonal fall in attendance, both of which also shorten waits.
8. The clinic's own report is a single pooled average, which blurs two kinds of patient.

`reports/cleaning_log_register.csv` lists what each step found and fixed.
