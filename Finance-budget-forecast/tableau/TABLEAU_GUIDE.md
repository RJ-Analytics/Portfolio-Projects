# Building the finance dashboard in Tableau Public

Tableau Public reads files, so I export the finished tables to `data/output/tableau_finance_data.xlsx` (one sheet per table) and connect to that.
Target: one dashboard, five worksheets, about 90 minutes the first time.

![Target dashboard](../images/dashboard_preview.png)

*A Python mock-up of the target layout. The Tableau version is interactive.*

## Colours (same palette as my portfolio site)

| Use | Hex |
|---|---|
| Actual revenue | `#2A6CB0` |
| Forecast and its range | `#9E6B12` |
| Budget, and anything that is context | `#8A97A8` |
| Overspend (costs above budget) | `#B5402F` |
| Text / KPI tile background | `#14233B` / `#EAF0F7` |

Rule I follow: red means "spent more than planned" everywhere on the page, nowhere else.

## Step 1. Connect

1. **Connect > Microsoft Excel**, choose `tableau_finance_data.xlsx`.
2. You will see six sheets. Each worksheet below uses **one** of them. Do not join them. Switch between them with the data source tabs at the bottom left.
3. In the data grid check: `month_start` is a Date; `is_estimated` is Boolean; `variance_pct` and the other `*_pct` columns in the cost tables are plain numbers (1.8 means 1.8%).

| Sheet | One row is... |
|---|---|
| `Accounts_monthly` | one account line in one month (540 rows), with budget, actual, variance |
| `Monthly_summary` | one month: revenue, costs, profit, budget (36 rows) |
| `Revenue_vs_forecast` | one month, with `actual`, `budget_revenue`, `forecast`, `low`, `high` as separate columns |
| `Budget_vs_actual_2025` | one cost line for 2025, plus a TOTAL row |
| `Opex_cumulative_2025` | one month of 2025 with running totals of cost budget and actual |
| `Yearly_summary` | one year: revenue, margins, growth |

## Step 2. Calculated fields

```text
Revenue 2025 (Yearly_summary)          IF [year] = 2025 THEN [revenue] END
Forecast H1 2026 (Revenue_vs_forecast) IF YEAR([month_start]) = 2026 THEN [forecast] END
Overspent? (Budget_vs_actual_2025)     [variance_pct] > 1
Running overspend (Opex_cumulative)    [cumulative_actual] - [cumulative_budget]
```

(The December 2025 row in `Revenue_vs_forecast` repeats the actual value in `forecast`, `low` and `high` so the lines join on the chart. That is why the 2026 filter matters for the KPI tile.)

## Step 3. The five worksheets

**1. KPI tiles.** One small worksheet per tile, no title, background `#EAF0F7`, number 24 pt bold, label 9 pt grey.
- *Revenue 2025*: `SUM(Revenue 2025)`, format `0.0,,"M"`.
- *Costs vs budget*: data source `Budget_vs_actual_2025`, filter `line` = TOTAL OPERATING COSTS, `AVG(variance_pct)`, format `+0.0"%"`.
- *H1 2026 forecast*: `SUM(Forecast H1 2026)`, format `0.0,,"M"`.
- *Operating margin 2025* and *Revenue growth 2025*: from `Yearly_summary`, filter year = 2025, use `operating_margin_pct` and `revenue_growth_pct`.

**2. Revenue and forecast** (`Revenue_vs_forecast`). The main chart.
- Columns: `MONTH(month_start)` > **Exact Date**, continuous.
- Rows: **Measure Values**. Keep `actual`, `budget_revenue`, `forecast`, `low`, `high`; remove the others.
- Marks: Line. Drag **Measure Names** to Color: actual `#2A6CB0`, budget `#8A97A8`, forecast `#9E6B12`, low and high `#9E6B12` at 40% opacity.
- Add a **Reference line** at 1 Jan 2026 (dashed grey, label "Forecast starts").
- Axis format `0,"k"`. Title: *Monthly revenue: a dip in January and February, then recovery*.
- Mark July 2023 as estimated: add a text annotation on that point ("estimated, source sheet blank").

**3. Costs vs budget by line** (`Budget_vs_actual_2025`).
- Filter out the TOTAL row (`line` is not TOTAL OPERATING COSTS).
- Rows: `line`, sorted by `variance_pct` descending. Columns: `variance_pct`. Colour: `Overspent?` (True `#B5402F`, False `#8A97A8`). Labels on, format `+0.0"%";-0.0"%"`.
- Title: *Costs finished 1.8% over budget; transport leads*. Add a reference line at 0.

**4. Running overspend** (`Opex_cumulative_2025`).
- Columns: `MONTH(month_start)` discrete. Rows: `Running overspend`. Mark type Area, colour `#B5402F` at 60% opacity. Label the last point.
- Title: *Running overspend vs budget builds up through the year*.

**5. Variance heat map (optional)** (`Accounts_monthly`).
- Filters: `section` = Operating expense, `year` = 2025. Rows `line`, Columns `month`, Colour `SUM(variance)`.
- Use a diverging palette centred on 0 with a **neutral grey** midpoint (red for over, blue-grey for under). Good for showing that transport was over budget in 10 of 12 months.

## Step 4. Assemble the dashboard

1. **New Dashboard**, size **Fixed 1200 x 800**.
2. Top to bottom: title text, KPI row (five tiles), revenue chart full width, then costs-by-line (left) and running overspend (right).
3. Use **Horizontal / Vertical layout containers** and padding 8 so spacing stays even.
4. Add a footer text box: *Synthetic data created for portfolio purposes. Forecast range is 80%, based on a six-month backtest. July 2023 is an estimate.*
5. Edit tooltips to read as sentences.

## Step 5. Publish and link it

1. **File > Save to Tableau Public As...** name it `Finance: budget vs actual and revenue forecast`.
2. When the browser opens, click **Share** and copy the link.
3. Paste it into the repo README (replace `YOUR-TABLEAU-PROFILE`) and onto the project card on your portfolio site.
4. If you want it on the site thumbnail, screenshot the published dashboard and save it as `assets/thumbnails/02-finance.png`.

## Common problems

| Problem | Fix |
|---|---|
| "N nulls" warning on the revenue chart | Normal (actual is empty for 2026, forecast is empty before Dec 2025). Right-click > **Hide Indicator** |
| Months show without the year | Use **Exact Date**, not Month |
| Variance % looks 100 times too small | These columns are already in percent. Do not format as % in Tableau; use the custom formats above |
| Workbook will not publish | In the data source tab choose **Extract** |
