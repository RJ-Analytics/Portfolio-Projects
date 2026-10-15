# Where the budget actually leaks

**Budget variance analysis for a distribution company: Python · SQL (MySQL) · Excel · Power BI**

*Author: [Your name] · Data: fully simulated · Currency: UGX*

A distribution company's finance team reviewed every cost line every month. It took days, and the board was still surprised by costs. This project
rebuilds the process on 24 months of messy ledger exports: clean and reconcile them, map accounts to budget lines, split every variance into
**volume, price and timing**, produce a short monthly exception list, and roll the forecast forward from actuals instead of rebuilding it each quarter.

## What it found (FY2025, simulated data)

| Measure | Result |
|---|---|
| Net sales | UGX 4,799.8m (+13.5% on FY2024) |
| Operating margin | **14.2%** (budget 13.8%; FY2024 11.9%; Q1 2024 10.6%) |
| Operating costs vs budget | UGX 614.3m vs 603.5m: **+1.8%** (+UGX 10.8m) |
| Where the overspend sat | **Q3: +UGX 24.7m (+17.6%)**, more than twice the full-year overspend. Q1 and Q4 were *under* budget |
| What was inside Q3 | 16.7m timing (annual fleet insurance paid in August, budgeted for November), 5.7m price (fuel), 2.3m volume |
| The real leak | Over the year timing nets to zero; the lasting overspend is price (+5.5m) and volume (+5.3m), concentrated in **fuel (+8.3m), third-party transport hire (+5.1m)**; salaries ran 5.9m under on vacancies. The top four overspent lines carry 79% of all overspend |
| Short list vs full review | 17 exception flags a year (about 1.4 a month) out of 243 line-months, covering 66% of the absolute variance |
| Forecast | Rolled forward after Q3: full-year error **+0.4%** vs +1.5% for carrying the budget. After Q1 and Q2 it was no better: nobody could see Q3 coming |

![Quarterly opex vs budget](reports/figures/01_quarterly_opex_budget_vs_actual.png)
![What sits inside each quarter's variance](reports/figures/03_variance_by_quarter_decomposition.png)

The Q4 underspend (-9.1m) looks like good news, but it contains +6.4m of price pressure hidden by the 16.4m of insurance timing that reversed. A
cost-centre review would have missed it; the three-way split shows it.

More charts: [line Pareto](reports/figures/04_line_variance_pareto.png) · [operating-profit bridge](reports/figures/05_operating_profit_bridge.png) ·
[line x quarter heat map](reports/figures/06_variance_heatmap_line_by_quarter.png) · [margin trend](reports/figures/02_operating_margin_trend.png) ·
[forecast back-test](reports/figures/07_forecast_backtest.png)

## How the project is built

```
raw exports (2 ledgers, budget sheets, sales system, fleet log)
   -> 01-03  clean, de-duplicate, map accounts to budget lines, repair journals, reconcile revenue      (Python)
   -> 04     budget-vs-actual P&L at line x depot x month
   -> 05-06  volume / price / timing split, ranking, exceptions, profit bridge, rolling forecast        (Python)
   -> 07     Excel variance model with live formulas and tie-out checks                                   (Excel)
   -> 08-09  star schema for Power BI; MySQL-ready tables                                                 (Power BI, SQL)
   -> sql/   quality checks, actual vs budget, decomposition, exception list, rolling forecast           (MySQL 8, window functions)
```

**Start with [`docs/01_step_by_step_guide.md`](docs/01_step_by_step_guide.md)**: it walks every step, says what to check, and links the detail docs.

## Run it
```bash
pip install -r requirements.txt
python run_all.py                           # about a minute; rebuilds everything from data/raw
python tests/validate_sql_on_sqlite.py      # 39 checks that the SQL logic reproduces the pandas numbers
```
MySQL: `mysql --local-infile=1 -u <user> -p < sql/01_schema_and_load.sql`, then run `sql/02` to `sql/06` in order.
Power BI: follow [`docs/05_powerbi_dashboard_guide.md`](docs/05_powerbi_dashboard_guide.md) (measures in `powerbi/measures.dax`).

## Repository layout
```
data/raw/            simulated exports + DATA_README.md (every built-in problem listed)
src/                 01-09 pipeline scripts, config.py, utils.py, plot_style.py
sql/                 01 schema+load, 02 quality checks, 03 actual vs budget, 04 decomposition, 05 exceptions, 06 forecast
excel/               variance_model.xlsx (~14,000 formulas, 10 tie-out checks)
powerbi/             exports/ (star schema CSVs), measures.dax, theme.json
reports/             figures/, tables/, cleaning logs
docs/                step-by-step guide, cleaning decisions, variance method, Excel guide, Power BI guide, GitHub guide
tests/               SQL cross-check
```

## The method in five lines
1. **Clean with evidence.** Every repair is logged and flagged; every journal must balance; budget subtotals typed by the finance team are used as control totals.
2. **Reconcile** ledger revenue to the sales system before trusting volumes (6 breaches caused by a system outage; 0 after the cut-off fix).
3. **Split** variance: volume = (actual - budget quantity) x budget rate; timing = what reverses within the year; price = the rest.
4. **Flag** a line in a month only if it is off by at least UGX 1m and 10%; mark flags cancelled by the neighbouring month as posting-lag noise.
5. **Forecast** by rolling from actuals, and back-test it against simply carrying the budget.

## Limitations (read these)
* **Simulated data.** The company is fictional and the numbers were generated to behave like real ledgers; effect sizes are illustrative. The margin level in particular is set by the simulation, not a benchmark.
* "Price" also absorbs efficiency and one-offs because the data cannot separate them; revenue mix inside a category sits in volume.
* About 2% of operating cost (243 ledger lines) had no depot; it is spread pro rata, so depot-level figures are estimates (company totals are exact).
* The forecast rule is deliberately simple and was back-tested on one year; it helped only after Q3.
* SQL was validated by reproducing the pandas results in SQLite; run it on MySQL 8 to confirm in your environment. The Power BI report is built from the guide, not shipped as a `.pbix`.

## Tools
Python (pandas, NumPy, matplotlib, openpyxl) · MySQL 8 (CTEs, window functions) · Excel (SUMIFS, conditional formats, charts, data validation) · Power BI (star schema, DAX, drill-through).

## Licence
MIT. See `LICENSE`.
