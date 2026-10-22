# Publishing to GitHub

## Before you push
- [ ] Put your name in `LICENSE` and `README.md` (search for `[Your name]`).
- [ ] `python run_all.py` finishes from a clean clone; `python tests/check_python_vs_r.py` prints 18/18.
- [ ] Open `excel/passthrough_workbook.xlsx`: the Checks sheet reads OK.
- [ ] The README says the data is simulated (it does).

## What goes in the repo
Commit `src/`, `r/`, `tests/`, `docs/`, `data/raw/` (about 100 KB), `excel/`, `reports/` (figures and tables). `data/processed/` is git-ignored because
`run_all.py` recreates it. Nothing is near GitHub's size limits.

## Commands
```bash
git init && git add . && git commit -m "Exchange-rate pass-through case study: cleaning, stationarity, R distributed-lag model, Excel sensitivity"
git branch -M main
git remote add origin https://github.com/<you>/fx-passthrough-inflation.git
git push -u origin main
```
Suggested name `fx-passthrough-inflation`. Description: "How much of a weaker currency reaches consumer prices: Python cleaning, R distributed-lag model, Excel sensitivity (simulated
data)". Topics: `econometrics`, `time-series`, `exchange-rate-pass-through`, `distributed-lag`, `r`, `python`, `excel`, `portfolio`.

## Make it easy to review
1. Lead the README with the result and the lag-profile chart (it does).
2. Point reviewers to `docs/03_model_and_method.md` and `reports/tables/robustness.csv`.
3. Link the repo from the project 3 card on the portfolio site. The card says the estimate was "stable when the 2020 shock was excluded": the
   repository shows 0.31 vs 0.32. It also shows where the estimate is not stable (controls, one year), which is a strength to keep visible.
