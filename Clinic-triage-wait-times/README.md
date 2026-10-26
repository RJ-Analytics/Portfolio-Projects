# Did the new triage rule shorten waits, or did attendance just fall?

**Clinic waiting-time analysis: Python · MySQL · R · Tableau**
*Author: [Your name] · Data: fully simulated · 39 weeks, one community clinic*

A community clinic changed its triage rule in week 19: booked patients with routine needs are fast-tracked to the first free doctor. The clinic reports one pooled average wait a month, and
at the same time attendance dipped seasonally and a third doctor started on Wednesdays. This project cleans the reception register, builds a weekly median wait in SQL, puts bootstrap
confidence bands on it in R, and separates what the rule did from what a quieter clinic did anyway, with a Tableau view the clinic lead can refresh.

## Result

| | Before the rule (weeks 1-18) | After (weeks 19-39) | Change (95% interval) |
|---|---|---|---|
| Median wait, **booked** patients | 61.5 min | **31 min** | **-30.5** (-41 to -19) |
| Median wait, walk-in patients | 54 min | 45 min | -9 (-18 to +2) |
| The clinic's pooled **average** wait | 69.7 min | 58.7 min | -16% |

![Weekly medians with bands](reports/figures/04_weekly_medians_with_bands.png)

**But about half of the fall is not the rule.** Waits track how busy the clinic is (about 3 minutes per extra visit per doctor-day), and visits per doctor-day fell from 45.3 to 41.9 after the rule
(a seasonal dip in attendance from week 24, plus the extra Wednesday doctor). Fitting that relationship on the pre-rule weeks only and asking what waits the post-rule load would have produced gives
**a rule effect of about -15 minutes (interval -30 to -6)**; a second method gives -11 (-21 to -1). Walk-ins pay a small price (+3 minutes, not distinguishable from zero).

![Observed vs expected](reports/figures/05_observed_vs_expected_booked.png)

**Why the clinic's own report missed it:** one pooled average blends two groups moving differently and a quieter clinic, so it shows a 16% fall and cannot say why. Patients who left before being seen
(5-10% of visits) are kept and counted: including them, booked waits fell 67 to 37 minutes.

More charts: [load vs wait](reports/figures/06_load_vs_wait.png) · [time to being seen](reports/figures/07_time_to_seen_booked.png) · [attendance](reports/figures/02_attendance_and_mix.png) ·
[report vs split](reports/figures/03_clinic_report_vs_split.png) · [cleaned waits](reports/figures/01_wait_distribution.png)

## How it is built
```
visit register (messy)  -> 01 clean: 3 date + 2 clock layouts, duplicates, swapped/AM-PM times, labels, leavers kept   (Python)
                        -> 02 weekly table: visits, doctor-days, load, medians; reproduces the clinic's own report      (Python)
                        -> sql/  weekly MEDIAN via ROW_NUMBER, before/after, load with window functions, extract        (MySQL 8)
                        -> r/    bootstrap bands, cluster bootstrap before/after, Kaplan-Meier, load adjustment         (R)
                        -> tableau/weekly_dashboard_data.csv + build guide                                              (Tableau)
                        -> tests/ SQL = pandas (29 checks); R = Python (15 checks)
```
**Start with [`docs/01_step_by_step_guide.md`](docs/01_step_by_step_guide.md).**

## Run it
```bash
pip install -r requirements.txt            # R 4.2+ with the packages in r/packages.txt
python run_all.py                          # about a minute; ends with 44 checks
```
MySQL: `mysql --local-infile=1 -u <user> -p < sql/01_schema_and_load.sql`, then `sql/02` to `sql/06`.

## Repository layout
```
data/raw/    simulated register, roster, change log, the clinic's monthly report + DATA_README.md
src/         01-03 Python (clean, weekly table, SQL export), config.py, utils.py
sql/         01 schema+load, 02 quality checks, 03 weekly medians, 04 before/after, 05 load, 06 dashboard extract
r/           01 weekly bootstrap, 02 before/after + Kaplan-Meier, 03 load-adjusted rule effect, 04 figures
tableau/     weekly_dashboard_data.csv (the dashboard's data source)
reports/     figures/, tables/, cleaning logs
docs/        step-by-step guide, cleaning decisions, method, Tableau guide, results and limits, GitHub guide
tests/       validate_sql_on_sqlite.py, check_python_vs_r.py
```

## Cleaning highlights (counted in `reports/cleaning_log_register.csv`)
15 test records and 60 duplicates removed; dates in three layouts and times in two parsed without guessing; 40 swapped arrival/consult times and 25 AM/PM errors repaired only when the repaired wait is
plausible; 12 wrong-year dates fixed and checked against neighbouring visit numbers; 370 blank arrival types inferred (flagged); the cleaned monthly averages reproduce the clinic's own report to 0.05 minute.

## Limitations
* **Simulated data from a queue model.** The conclusions illustrate the method; they are not a finding about a real clinic.
* Observational, one clinic, 39 weeks. The load adjustment assumes the load-wait relationship is the same before and after; 7 of 21 post-rule weeks are quieter than any pre-rule week, so the line is extended there (the inside-range check gives -13).
* Seasonal attendance and the extra doctor cannot be separated; weekly medians are volatile near capacity (weeks 21 and 23 after the rule: 86 and 92 minutes).
* Tableau workbooks are binary, so the dashboard is described and its data supplied; build it from `docs/04_tableau_dashboard_guide.md`.

## Tools
Python (pandas, statsmodels, matplotlib) · MySQL 8 (window functions) · R (ggplot2, survival, sandwich) · Tableau.

## Licence
MIT. See `LICENSE`.
