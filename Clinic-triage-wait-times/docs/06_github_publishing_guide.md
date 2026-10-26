# Publishing to GitHub

## Before you push
- [ ] Put your name in `LICENSE` and `README.md` (search for `[Your name]`).
- [ ] `python run_all.py` finishes from a clean clone and ends with 15/15 and 29/29 checks.
- [ ] Build the Tableau view from `docs/04_tableau_dashboard_guide.md`, export screenshots to `reports/dashboard/`, and link them in the README.
- [ ] The README says the data is simulated (it does).

## What goes in the repo
Commit `src/`, `r/`, `sql/`, `tests/`, `docs/`, `tableau/`, `data/raw/` (about 2 MB) and `reports/`. `data/processed/` and `data/sql_ready/` are git-ignored: `run_all.py` recreates them.

## Commands
```bash
git init && git add . && git commit -m "Clinic triage wait times: cleaning, weekly medians in SQL, bootstrap and load adjustment in R, Tableau extract"
git branch -M main
git remote add origin https://github.com/<you>/clinic-triage-wait-times.git
git push -u origin main
```
Suggested description: "Did a new triage rule shorten clinic waits, or did attendance just fall? Python cleaning, MySQL weekly medians, R bootstrap and load adjustment, Tableau (simulated data)". Topics: `healthcare-analytics`,
`queueing`, `bootstrap`, `sql`, `r`, `python`, `tableau`, `portfolio`.

## Portfolio site note
The card says "weeks 1 - 18" under the dashboard thumbnail. In the data, weeks 1-18 are the weeks **before** the rule; the series runs to week 39. Either change the caption to "weeks 1 - 39" or keep it and explain that the
dashboard compares weeks 1-18 with what follows.
