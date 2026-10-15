# Excel variance model (`excel/variance_model.xlsx`)

The workbook is built by `src/07_build_excel_model.py`. Python writes the inputs and the formulas; Excel (or LibreOffice) calculates. It holds
about 14,000 formulas and no macros. Colour code: **blue text = input, black = formula, green = pulled from another sheet, yellow fill = an
assumption you may change.**

| Sheet | What it does | Key formulas |
|---|---|---|
| README | Purpose, method, colour code | |
| Assumptions | Focus year, exception thresholds (UGX 1,000,000 and 10%), forecast cut-off month (3-11) | Change these and watch the other sheets move |
| Quarterly | Budget, actual, variance and the volume / price / timing split by quarter, focus year and prior year, plus two charts | `SUMIFS` over Opex_Data; check column must be 0 |
| Line_Summary | Full-year split for each of the 22 opex lines, rank and running share (Pareto) | `SUMIFS`, `RANK`, running `SUM` |
| Exceptions | Four line x month grids (budget, actual, variance, flag). Flagged cells are shaded | `IF(AND(ABS(var)>=min, ABS(var)/budget>=pct),1,0)` plus conditional formatting |
| Rolling_Forecast | Full-year forecast at the chosen cut-off versus carrying the budget, with errors by line | `SUMIFS` with `"<="&cutoff`; `IF(timing line, MAX(FYB,YTD), YTD + remaining x ratio)` |
| Margin | Monthly P&L inputs and the quarterly operating-margin table and chart | `SUMIFS` on quarter label |
| Opex_Data | 1,718 rows: budget line x depot x month with budget, actual, quantities, and the formulas behind the split | volume `(qa-qb)*budget/qb`; timing uses `SUMIFS` over the year |
| Checks | Ten tie-outs between sheets and against the Python results | all must read OK |

## Things worth trying (and what you should see)
1. Set the cut-off to 6, then 9 (`Assumptions!B6`). The rolling error at cut-off 9 is +0.4% against +1.5% for the static forecast.
2. Lower the UGX threshold to 500,000: the Exceptions grid fills with more shaded cells (30 for FY2025 at 10%).
3. Set the focus year to 2024: Quarterly, Line_Summary and Exceptions show the quiet year for contrast (line order is fixed at build time, so the
   Pareto share is meaningful for the build year only).

## Limits
Row order in Line_Summary and Exceptions was set when the workbook was built (largest FY2025 variance first); values and ranks recalculate, order does
not. The depot-level data in Opex_Data already includes the pro-rata spread of unallocated costs. Excel 2016+ or LibreOffice 7+ is fine; no dynamic arrays are used.
