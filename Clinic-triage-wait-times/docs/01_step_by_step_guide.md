# Step-by-step guide: from a messy register to a weekly dashboard

Follow in order. Each step says what you do, why, how, and what you should see.

## 0. Set up
```bash
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# R 4.2+ with:  install.packages(c("sandwich","lmtest","survival","ggplot2","scales"))     (r/packages.txt)
python run_all.py                                          # everything below, about a minute, ends with 44 checks
```
**The question.** A community clinic changed its triage rule so that booked patients with routine needs are fast-tracked. Did waits fall, by how much, and
how much of the fall is the rule rather than a quieter clinic? Why it matters: the clinic reports one pooled average wait, and a seasonal dip in
attendance can make any change look better than it is.

## 1. Read the data and the change log before touching anything (`data/raw/DATA_README.md`)
Note the dates of the changes: the register software upgrade (formats change on 14 Apr), the triage rule (9 Jun), a third Wednesday doctor (13 Aug). Any
analysis that ignores the last one will credit the rule with the doctor's effect.

## 2. Clean the register - `src/01_clean_register.py`
| Sub-step | Result |
|---|---|
| Remove 15 test records and 60 duplicate rows (after proving the duplicates are identical) | 18,595 to 18,520 rows |
| Parse three date and two clock layouts with explicit patterns | no guessing day/month; 13,769 rows use AM/PM |
| Fix 12 wrong-year dates and check each against the neighbouring Visit_IDs | IDs run in time order, so the repaired date must sit between its neighbours |
| Swap back 40 rows where arrival and consult time were typed in each other's box | negative wait of up to 6 hours means swapped |
| Add 12 hours to 25 consult times typed AM instead of PM | accepted only if the repaired wait is 0-8 hours |
| Standardise arrival type; infer the 370 blanks (209 Booked from an appointment time or fast-track tag; 161 Walk-in) | flagged `type_inferred`; about 96% right |
| Derive the 185 blank outcomes from whether a consult time exists | outcome and consult time never disagree |
| Keep patients who left unseen, flagged | 7.3% of booked and 9.8% of walk-in visits before the rule |

**Check yourself:** 18,520 clean visits; median wait for booked patients 61.5 minutes before the rule, 31 after. The cleaned monthly average wait reproduces the
clinic's own report to within 0.05 minute (`reports/tables/monthly_reconciliation.csv`), which proves the cleaning did not change what the clinic already reported.

![Waits](reports/figures/01_wait_distribution.png)

## 3. Build the weekly table - `src/02_build_weekly.py`
Weeks run Monday to Saturday from 3 Feb (weeks 1-39). For each week: visits by type, doctor-days (roster, 10 missing days filled with the usual number for that
weekday and staffing period), visits per doctor-day (the "busyness" measure), medians and left-unseen rate.

![Attendance](reports/figures/02_attendance_and_mix.png)

Attendance dipped from week 24 (about 6% fewer visits a week than before the rule) and a third doctor started on Wednesdays in week 33: visits per doctor-day fell
from 45.3 (weeks 1-18) to 41.9 (weeks 19-39). Waits move with that number (about 3 minutes per extra visit per doctor-day).

![Report vs split](reports/figures/03_clinic_report_vs_split.png)

## 4. Weekly medians in MySQL - `sql/03_weekly_medians.sql`
MySQL has no `MEDIAN()`. Rank the waits inside each week and arrival type with `ROW_NUMBER()`, count them with `COUNT() OVER`, and average the middle one or two rows.
`sql/04` repeats it for before/after and replicates the clinic's pooled report; `sql/05` adds load with moving averages (`AVG() OVER`, `LAG()`); `sql/06` is the extract
the dashboard reads. `tests/validate_sql_on_sqlite.py` proves the SQL reproduces the pandas numbers (29 checks).

## 5. Bootstrap bands in R - `r/01_weekly_bootstrap.R`
A weekly median from about 100 visits is itself uncertain. Resample the visits inside each week 2,000 times and take the 2.5th and 97.5th percentiles of the medians. Median
band width for booked patients is about 15 minutes: weekly bumps smaller than that are noise.

![Weekly medians](reports/figures/04_weekly_medians_with_bands.png)

## 6. The before/after change - `r/02_before_after.R`
Median wait for booked patients: 61.5 to 31 minutes (change -30.5; 95% interval -41 to -19), computed by resampling **weeks** within each period, because visits in the same
week share the same busyness. Walk-ins: 54 to 45 (-9; interval -18 to +2). The clinic's pooled average fell 16% (69.7 to 58.7); booked medians fell 50%.
Patients who left unseen are counted with a Kaplan-Meier median (leavers are censored, not dropped): booked 67 to 37 minutes.

## 7. Separate the rule from the quiet - `r/03_triage_effect.R`
Using only the weeks before the rule, fit weekly median wait against visits per doctor-day (R-squared 0.44). Apply that line to the load actually seen afterwards: that is the wait
expected without the rule. Observed minus expected: **-15 minutes (interval -30 to -6)** for booked patients. A second method (one regression on all weeks with a post-rule
indicator, Newey-West errors) gives -11 (-21 to -1). So roughly half of the 30-minute fall is the rule and half is lower load.

![Observed vs expected](reports/figures/05_observed_vs_expected_booked.png)
![Load vs wait](reports/figures/06_load_vs_wait.png)

## 8. The dashboard - `tableau/` and `docs/04_tableau_dashboard_guide.md`
`tableau/weekly_dashboard_data.csv` is the one data source: a row per week and arrival type with the median, band, visits, load and left-unseen rate. The guide builds the view and
says how the clinic lead refreshes it each week.

## 9. Prove the pieces agree
`tests/check_python_vs_r.py` (15 checks): R's weekly medians, before/after medians, adjusted effects and load slope equal an independent Python calculation.
`tests/validate_sql_on_sqlite.py` (29 checks): the SQL equals pandas, including the clinic's own monthly figures.

## If something does not match
| Symptom | Likely cause |
|---|---|
| `year fix ... does not fit its neighbours` | A wrong-year date that is not simply the year: inspect the row |
| `implausible waits remain` | A new kind of time error in the register |
| `cleaned data do not reproduce the clinic's own monthly figures` | A cleaning step changed which visits count |
| R: `there is no package called ...` | Install the packages in `r/packages.txt` |
