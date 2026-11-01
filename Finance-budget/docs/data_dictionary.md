# Data dictionary

All data is synthetic. Amounts have no currency symbol (the same as on my portfolio dashboard).
The business, "Nile View Traders", is invented: a Kampala shop with retail, wholesale and delivery-fee income.

## data/raw (what the owner handed over)

| File | Layout | Problems |
|---|---|---|
| `accounts_2023.xlsx` | 12 sheets (Jan ... Sept). Header on row 5, section titles (INCOME, COST OF SALES...) as rows, totals typed in | **Amounts in thousands**; July sheet blank; text numbers; notes in cells |
| `accounts_2024.xlsx` | 13 sheets (Oct is in twice). Header on row 3, columns `Line Item`, `Group`, `Amount (UGX)` | sheet names in 3 styles; blanks; one extra zero in a revenue cell |
| `accounts_2025.xlsx` | 12 sheets. Header on row 2 | **costs entered as negatives**; `UGX 197,035` text; blanks; extra zeros |
| `budgets.xlsx` | 3 sheets (FY2025, 2023 Budget, 2024) with the months **across** the page | sheets out of order; names spelled differently; one stale Total |

Each monthly sheet reports its own totals (`TOTAL INCOME`, `TOTAL COST OF SALES`, `TOTAL EXPENSES`, `NET PROFIT`). The cleaning uses them as an answer key.

## data/clean

| File | One row is... |
|---|---|
| `accounts_monthly_clean.csv` | one account in one month: 36 months x 15 accounts = 540 rows |
| `monthly_summary.csv` | one month (36 rows): revenue, cost of sales, operating expenses, profit, budget |

`accounts_monthly_clean.csv` columns: `month_start`, `year`, `month`, `section` (Revenue / Cost of sales / Operating expense), `line` (15 standard names), `actual`, `budget`, `is_estimated` (True only for July 2023), `fix_note` (what I did to this cell, if anything).

## The 15 accounts

Revenue: Retail Sales, Wholesale Sales, Service Income. Cost of sales: Cost of Goods Sold.
Operating expenses: Salaries & Wages, Rent, Transport, Marketing, Utilities, Insurance (paid quarterly), Repairs & Maintenance, Office Supplies, Professional Fees (paid quarterly), Bank Charges, Licences & Permits (paid in January).

## data/output

| File | Content |
|---|---|
| `budget_vs_actual_2025.csv` | each cost line: budget, actual, variance, variance %, share of the overspend |
| `overspend_pct_by_year.csv` | variance % per cost line for 2023, 2024, 2025 |
| `opex_monthly_2025.csv`, `variance_by_line_and_month_2025.csv` | monthly cost budget, actual, running totals |
| `yearly_summary.csv` | revenue, margins, growth, vs budget, per year |
| `backtest_results.csv`, `backtest_detail.csv` | four forecast methods tested on Jul-Dec 2025 |
| `seasonal_index.csv` | the 12 seasonal indexes |
| `forecast_h1_2026.csv` | forecast, 80% range, same month last year |
| `kpis.csv` | the headline numbers quoted in the README |
| `tableau_finance_data.xlsx` | all of the above tables for Tableau Public |

**Sign convention:** variance = actual - budget. For a cost, a positive variance means overspent.
