# Raw data guide

**Everything here is simulated.** The company, "Pearl Crest Distributors Ltd", is fictional: a wholesale distributor of fast-moving consumer goods
with a Kampala head office and warehouse and three depots (Jinja, Mbarara, Gulu). Amounts are in Ugandan shillings (UGX). The fiscal year is the
calendar year. The 24 months run from January 2024 to December 2025. The data was generated to behave like real finance exports, including their
faults, so the cleaning steps have real work to do. It contains no real person, customer, supplier or company.

## Files

| File | What it is | Rows | Notes |
|---|---|---|---|
| `gl_exports/gl_2024_legacy.csv` | General-ledger journal lines from the **old accounting system** (2024) | 19,789 | Different column names, `dd/mm/yyyy` dates (some ISO, some `dd-Mon-yyyy`), account codes like `6-200`, amounts as text with commas, no accounting-period column |
| `gl_exports/gl_2025_erp.csv` | Journal lines from the **new ERP** (2025) | 19,595 | ISO dates, an explicit `period` column, plain-number amounts |
| `budget/budget_FY2024.csv`, `budget_FY2025.csv` | The board-approved operating budget as maintained in a spreadsheet | 164 rows each, including title and total rows | Wide layout (one column per month), title rows, blank cells where Excel cells were merged, subtotal rows inside the data, numbers as text |
| `budget/budget_drivers.csv` | Budgeted quantities behind variable lines (cases by category, fuel litres, delivery km) | 672 | Long format |
| `sales_system_monthly.csv` | Monthly cases and net sales by depot and category from the **sales system** | 483 | Used to reconcile ledger revenue and to get volumes |
| `fleet_log_monthly.csv` | Monthly delivery km and fuel litres per depot from the fleet log | 98 | Numbers carry units (`2,398 km`) |
| `chart_of_accounts.csv` | Current chart of accounts | 45 | |
| `account_budget_map.csv` | Which budget line each ledger account rolls into | 38 | Deliberately incomplete: retired account 6330 and suspense 6999 are not in it |
| `budget_lines.csv` | The budget structure: 34 lines (5 revenue, 7 cost of sales, 22 operating expense) | 34 | Says whether a line is Fixed, Variable, Lump sum or Phased, and which driver moves it |
| `depots.csv` | Depot ids, names, regions | 4 | |

### Ledger columns (after the two schemas are aligned in step 1)
`journal_id, line_no, posting_date, period, journal_type (SJ sales, PJ purchase, PAY payroll, GJ general), account_code, depot_id, cost_centre, narration, debit, credit, counterparty`.
Every journal is double-entry (debits = credits), which is what makes the balance check possible.

## Problems deliberately built into the data (your cleaning checklist)

| # | Problem | Where | Size |
|---|---|---|---|
| 1 | Two different schemas for 2024 and 2025 | GL exports | 19,789 + 19,595 rows |
| 2 | Three date formats | 2024 file | 210 ISO, 214 `dd-Mon-yyyy`, rest `dd/mm/yyyy` |
| 3 | Account codes with stray spaces or no hyphen | 2024 file | 120 lines |
| 4 | Amounts as text with commas; negatives in brackets | 2024 file | 23 bracketed debits |
| 5 | Duplicated export lines | both | 356 exact (month-end re-export) + 150 differing only in text case |
| 6 | Expense debits keyed 10x too high (journal does not balance) | both | 14 lines |
| 7 | Payables (contra) line missing from the export | both | 24 journals |
| 8 | A retired account not in the chart (6330) | 2024 file | 36 lines |
| 9 | Suspense postings (6999) that need reclassifying from the narration | both | 150 lines, 15 with no usable narration |
| 10 | Whole journals exported without a depot | both | 798 lines in 400 journals; 120 journals also lost the city from the narration |
| 11 | Accounting period later than posting month (invoice dated before close, booked after) | 2025 file | 220 lines |
| 12 | Sales-system outage: catch-up journal lands in the next month | 2024 file | 3 month-end cases |
| 13 | Narration noise (upper case, extra spaces) | both | ~2,700 lines |
| 14 | Budget layout problems: title rows, merged-cell blanks, embedded totals, text numbers, renamed lines between years | budget files | 35 total rows and 11 renamed lines in FY2024 |
| 15 | Sales system: inconsistent category spellings, duplicate rows, a missing depot-month (Gulu, Aug 2024) | sales file | 20 spellings, 8 duplicates, 1 gap |
| 16 | Fleet log: units in the numbers, duplicate rows, one blank | fleet file | 2 duplicates, 1 blank |

The cleaning log (`reports/cleaning_log_*.csv`) lists what each step found and changed.

## What is not in the data
No payroll detail, no customer-level sales, no balance-sheet reporting (balance-sheet accounts appear only as the other side of journals), no
foreign currency. Real ledgers have more noise than this; treat the results as a demonstration of method, not as benchmarks.
