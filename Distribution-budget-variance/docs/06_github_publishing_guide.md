# Publishing to GitHub

## Before you push
- [ ] Put your name in `LICENSE` and `README.md` (search for `[Your name]`).
- [ ] Run `python run_all.py` from a clean clone; it should finish with no errors. Run `python tests/validate_sql_on_sqlite.py`: 39/39 pass.
- [ ] Open `excel/variance_model.xlsx`; the Checks sheet reads OK throughout.
- [ ] Build the Power BI report, export 2-3 screenshots to `reports/dashboard/` and link them in the README.
- [ ] Confirm the README says the data is simulated (it does) and that no real company is named.

## What goes in the repo
Commit: `src/`, `sql/`, `tests/`, `docs/`, `data/raw/` (small, and it is the evidence), `excel/variance_model.xlsx` (about 1 MB), `powerbi/` (CSV exports 4 MB,
measures, theme), `reports/` (figures, tables, cleaning logs). `data/processed/` and `data/sql_ready/` are git-ignored because `run_all.py` recreates
them. No file is near GitHub's 100 MB limit, so no Git LFS is needed.

## Commands
```bash
git init && git add . && git commit -m "Budget variance case study: cleaning, variance split, Excel, SQL, Power BI"
git branch -M main
git remote add origin https://github.com/<you>/distribution-budget-variance.git
git push -u origin main
```
Suggested repository name `distribution-budget-variance`; description "Budget vs actual for a distribution company: ledger cleaning in Python,
volume/price/timing variance model in Excel, SQL checks, Power BI dashboard (simulated data)". Topics: `finance-analytics`, `budget-variance`,
`power-bi`, `sql`, `excel`, `python`, `pandas`, `data-cleaning`, `portfolio`.

## Make the repo easy to review
1. The first screen of the README should show the headline numbers and one chart. It does; keep it that way.
2. Pin the three things a reviewer will check: `docs/02_cleaning_decisions.md`, `docs/03_variance_method.md`, the Checks sheet.
3. Link the repo from the portfolio card for project 2. The card currently says "4.8M"; the data is UGX 4.8 billion (4,800m), so change the label to
   "UGX 4.8bn" to match.
4. Keep commits meaningful (one per step is fine) and tag a release `v1.0` when you are done.
