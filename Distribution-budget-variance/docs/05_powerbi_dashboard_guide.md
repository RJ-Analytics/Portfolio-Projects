# Power BI dashboard guide

The repo ships model-ready CSVs, a theme and every DAX measure; you build the `.pbix` by following this guide (about 90 minutes). The `.pbix` is a
binary, so it is not committed; add screenshots to `reports/dashboard/` and link them in the README instead.

## 1. Load the data
Power BI Desktop > Get data > Text/CSV, folder `powerbi/exports/`. Load: `fact_pnl_monthly`, `fact_drivers`, `fact_exceptions`,
`fact_forecast_backtest`, `fact_forecast_by_line`, `fact_gl_lines`, `dim_date`, `dim_budget_line`, `dim_depot`.
In Power Query set types: `month_start` = Date; every `_ugx` column = Fixed decimal number; `is_focus_year` = True/False.
Do not load `fact_gl_lines` into the report page visuals; it is only for drill-through (1 row per ledger line, 29,822 rows).

## 2. Model (star schema)
```
dim_date (month_start) 1 ---- * fact_pnl_monthly * ---- 1 dim_budget_line (budget_line_id)
dim_depot (depot_id)   1 ---- *        |
                                        (fact_drivers and fact_gl_lines relate to the same three dimensions;
                                         fact_exceptions relates to dim_date and dim_budget_line)
```
All relationships: single direction, one-to-many from dimension to fact. Do **not** mark `dim_date` as a date table (it is monthly, not daily); the
YTD measures use `year` and `month_no` instead of time-intelligence functions. Hide the key columns on the fact tables. In `dim_date` set "Sort by
column": `month_name` by `month_no`, `quarter_label` by `year_month`.

## 3. Measures
Create an empty table `_Measures` and paste the contents of `powerbi/measures.dax` (one measure at a time: Modeling > New measure). Format
`Actual UGX`, `Budget UGX`, `Variance UGX` as whole numbers with thousands separators; `Variance %`, margins as 0.0%. The display helpers divide by
1,000,000 for card visuals ("UGX m"). Add `Split Check` to a table once and confirm it shows 0.

## 4. Theme
View > Themes > Browse for themes > `powerbi/theme.json`. Colours: teal for actual, orange for emphasis, red/green for bad/good.

## 5. Page 1 - Overview ("Is the plan holding?")
| Visual | Fields | Notes |
|---|---|---|
| Slicers | `dim_date[year]`, `dim_depot[depot_name]` | Year slicer default 2025 |
| Cards (4) | `Revenue`, `Operating Margin %`, `Opex Variance %`, `Opex Variance UGX` (as UGX m) | Subtitle shows budget margin via `Operating Margin % Budget` |
| Clustered column | Axis `dim_date[quarter_label]`; values `Opex`, `Opex Budget` | Data labels on; title "Operating expenses: budget vs actual" |
| Line | Axis `quarter_label`; values `Operating Margin %`, `Operating Margin % Budget` | Shows the rising margin and the Q4 dip |
| Matrix | Rows `dim_budget_line[cost_group]` > `budget_line`; values `Budget UGX`, `Actual UGX`, `Variance UGX`, `Variance %` | Conditional formatting on Variance: font colour by field `Variance Colour` |

## 6. Page 2 - Variance drivers ("What is inside it?")
| Visual | Fields | Notes |
|---|---|---|
| Stacked column | Axis `quarter_label`; values `Opex Volume Effect`, `Opex Price Effect`, `Opex Timing Effect` | Same story as `reports/figures/03_...png`; add `Opex Variance UGX` as a line |
| Bar chart | Axis `budget_line` (filter section = Operating expense); value `Variance UGX`; sort descending | Filter: Top N = 10 by `Variance UGX` (largest overspends); add a second visual for the bottom 3 (underspends) |
| Decomposition tree | Analyse `Variance UGX`; explain by `dim_budget_line[cost_group]`, `budget_line`, `dim_depot[depot_name]` | Lets a reader walk from a quarter to a line to a depot |
| Tooltip page | Small table of the three effects for the hovered line | Report page > Page information > Allow use as tooltip |
| Drill-through page | Table of `fact_gl_lines`: `journal_id`, `posting_date`, `narration`, `counterparty`, `pnl_amount_ugx` | Drill-through field `dim_budget_line[budget_line]`: right-click any line to see its journals |

## 7. Page 3 - Exceptions and forecast ("What do I act on?")
| Visual | Fields | Notes |
|---|---|---|
| Table | `fact_exceptions`: `month_start`, `budget_line`, `budget_ugx`, `actual_ugx`, `variance_ugx`, `main_driver`, `offset_by_adjacent_month` | The monthly review list. Sort by month then abs variance |
| Cards | `Exception Count`, `Share of Exceptions Offset` | Compare with the number of line-months a full review covers (243 per year) |
| Clustered column | Axis `fact_forecast_backtest[cutoff]`; values `Static Forecast Error %`, `Rolling Forecast Error %` | Shows the rolling method wins after Q3 only |
| Table | `fact_forecast_by_line` | Line-level static vs rolling at the Q3 cut-off |

## 8. Polish and publish
Titles that state the message ("Q3 overspend was mostly timing"), not the field names. Consistent number format (UGX m, one decimal). Colour is never the only
signal (variances also carry a +/- sign). Check on a phone layout. Publish to a workspace, then export a PDF for people without a licence.

## 9. Checks before you trust it
FY2025 `Operating Margin %` = 14.2%; `Opex Variance %` = 1.8%; Q3 `Opex Timing Effect` = 16.7m; `Split Check` = 0; the exception table has 17 rows for 2025.
These match `reports/tables/` and the Excel Checks sheet.
