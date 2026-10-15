# Step-by-step guide: from raw ledgers to a budget-variance dashboard

This guide walks the project in the order you would do it at work. Each step says **what you do, why, how, and what you should see**, so you can
follow it, check yourself, or explain it in an interview. Commands run from the project root.

## 0. Set up (5 minutes)
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_all.py                                     # runs everything below in order, ~1 minute
```
You can also run one script at a time: `cd src && PYTHONPATH=. python 01_clean_gl.py` (Windows PowerShell: `$env:PYTHONPATH="."`).

**The business question.** A distribution company reviewed every cost line every month, which took days, and the board kept being surprised by
costs. Which lines actually mattered, what sat inside each variance (volume, price, timing), and can the forecast be rolled forward instead of rebuilt?

## 1. Understand the data before touching it (read `data/raw/DATA_README.md`)
Open each raw file and look at ten rows. Notice: the two ledger exports use different column names; the budget is a spreadsheet printout; amounts are
text. Write down what you expect to find wrong. Habit worth building: *list the problems you expect, then check the data for them*.

## 2. Clean the ledger - `src/01_clean_gl.py`
| Sub-step | What happens | Evidence in the log |
|---|---|---|
| Align schemas | 2024 legacy columns renamed to the ERP names; three date formats parsed; `6-200` becomes `6200`; `(450,000)` becomes a credit | 19,789 + 19,595 rows read, 39,384 after union |
| Remove duplicates | Key is `(journal_id, line_no)`. The script first proves every duplicate has the same date, account and amount, then drops them | 506 dropped |
| Map accounts to budget lines | Join to `account_budget_map.csv`; retired account 6330 handled by a documented rule; suspense 6999 reclassified from narration keywords, otherwise parked in sundry and flagged | 36 + 135 + 15 lines |
| Check every journal balances | Debits must equal credits. 14 journals fail because the expense was keyed 10x too high: they balance again when divided by 10, so they are fixed. 24 more lost their payables line in the export: the expense is right, so they are flagged, not changed | `reports/tables/journal_exceptions.csv` |
| Fix the period | The ERP `period` is the accounting month and is kept even when later than the posting date. Sales catch-up journals after an outage are moved back to the month the sales happened | 220 + 36 lines |
| Fill missing depots | From another line of the journal, then from the city in the narration, otherwise `UNA` (unallocated) | 555 filled, 243 left as UNA |
| Final proof | Debits = credits across the whole ledger (excluding the 24 flagged journals) | the script asserts it |

**Check yourself:** `data/processed/gl_clean.csv` has 38,878 lines; the script prints no errors; FY2025 revenue from `gl_pnl.csv` is UGX 4,799.8m.

## 3. Clean the budget - `src/02_clean_budget.py`
Skip the title rows, fill down the blank Section/Budget-line cells (they were merged cells), set aside the embedded subtotal rows, convert text to
numbers, unpivot the twelve month columns into rows, and map the renamed FY2024 labels (e.g. "Fuel" to "Fuel - delivery fleet") to stable ids.
Then use the subtotal rows the finance team typed as **control totals**: the script fails if the cleaned rows do not add up to them.
**Check yourself:** FY2025 budget = revenue 4,700.0m, cost of sales 3,445.8m, opex 603.5m.

## 4. Clean the operational feeds and reconcile revenue - `src/03_clean_operations.py`
Standardise category spellings, drop duplicate rows, strip units from numbers. Then **reconcile**: ledger revenue vs sales-system net sales for
every depot-month. Read by posting month, 6 depot-months disagree by more than 0.5% (the outage catch-ups); after the cut-off fix, none do. One
depot-month is missing from the sales export (Gulu, Aug 2024) and is rebuilt from ledger revenue.
Why reconcile? If two systems agree, you can trust the volumes you are about to use for the volume variance.

## 5. Build the budget-vs-actual P&L - `src/04_build_pnl.py`
Spread the unallocated-depot costs pro rata (same line, same month) so depot views stay usable, then join actual to budget at line x depot x month.
Produces the headline tables and two charts.
**Check yourself:** FY2025 operating margin 14.2% (budget 13.8%); operating expenses 614.3m vs 603.5m budget, +1.8%.

![Quarterly opex](../reports/figures/01_quarterly_opex_budget_vs_actual.png)

## 6. Split the variance - `src/05_variance_analysis.py`
Every opex variance is split into volume, price/rate and timing (rules in `03_variance_method.md`). Q3 FY2025 is +24.7m over budget: 16.7m is
timing (the annual fleet insurance was paid in August instead of November and reverses in Q4), 5.7m is price (fuel) and 2.3m is volume.
Then lines are ranked, an **exception list** is produced (a line is flagged in a month when it is off by at least UGX 1m *and* at least 10%), and the
operating-profit bridge is built.

![Variance by quarter](../reports/figures/03_variance_by_quarter_decomposition.png)

## 7. Roll the forecast forward - `src/06_rolling_forecast.py`
At each quarter-end of FY2025, forecast the full year two ways: carry the budget forward, or roll forward from actuals. This is a back-test, so you
can see whether the method earns its keep. (It does after Q3; it does not help after Q1 or Q2, because nobody could have foreseen the Q3 events.)

## 8. Build the Excel model - `src/07_build_excel_model.py`
Writes `excel/variance_model.xlsx` with **live formulas** so a finance user can change a threshold or the forecast cut-off. The Checks sheet ties
it to the Python results. See `04_excel_model_guide.md`.

## 9. Load to MySQL and query - `sql/01` to `sql/06`
Run `python src/09_export_sql_ready.py` (already done by `run_all.py`), then `mysql --local-infile=1 -u <user> -p < sql/01_schema_and_load.sql`, then
the numbered query files in order. They repeat the checks, the decomposition, the exception list and the forecast in SQL (CTEs, window functions,
anti-joins). `python tests/validate_sql_on_sqlite.py` proves the SQL logic reproduces the pandas numbers (39 checks).

## 10. Visualise in Power BI - `powerbi/` and `05_powerbi_dashboard_guide.md`
Load the CSVs in `powerbi/exports/`, relate them as a star schema, paste the measures from `powerbi/measures.dax`, build three pages (Overview,
Variance drivers, Exceptions and forecast), apply `powerbi/theme.json`. Take screenshots into `reports/dashboard/` for the README.

## 11. Publish - `06_github_publishing_guide.md`

## If something does not match
| Symptom | Likely cause |
|---|---|
| `ModuleNotFoundError: config` | Run scripts from `src/` with `PYTHONPATH=.` or just use `python run_all.py` |
| `unmapped budget line names` | A new label appeared in the budget; add it to `ALIASES` in `02_clean_budget.py` |
| `trial balance does not balance` | A new ledger problem: inspect `reports/tables/journal_exceptions.csv` |
| Excel shows 0 or blanks | Open in Excel and let it recalculate (or run `run_all.py` with LibreOffice installed) |
