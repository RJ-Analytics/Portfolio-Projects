# Building the dashboard in Tableau Public

Tableau Public cannot connect to a MySQL server, so I export the finished tables to files and connect to those.
Everything you need is already in `data/output/tableau_data.xlsx` (one sheet per table).
Target: one dashboard, five worksheets, about 90 minutes the first time.

![Target dashboard](../images/dashboard_preview.png)

*The picture above is a Python mock-up of the target layout. The Tableau version is interactive.*

## Colours and fonts (same as my portfolio site)

| Use | Hex |
|---|---|
| 2025 actual, highlighted bars | `#2A6CB0` |
| Forecast and its range | `#9E6B12` |
| 2024 and everything that is not the point | `#8A97A8` |
| Text | `#14233B` |
| KPI tile background | `#EAF0F7` |

Rule I follow: one colour carries the message, grey carries the context.

## Step 1. Connect to the data

1. Open Tableau Public, **Connect > Microsoft Excel**, pick `tableau_data.xlsx`.
2. Drag **Orders** onto the canvas. Do **not** join the other sheets. Each worksheet below uses the one sheet it needs, and you switch with the data source tab at the bottom left.
3. Check the types in the grid: `order_date` and `month_start` should be Date, `is_sale` should be Boolean (True/False), `sales_amount` a number.

`sales_amount` is `total_amount` for completed orders and 0 for cancelled/returned ones, so you can sum it without a filter.

## Step 2. Calculated fields (Orders sheet)

Create these with **Analysis > Create Calculated Field**.

```text
Sales 2025         IF [year] = 2025 THEN [sales_amount] END
Sales 2024         IF [year] = 2024 THEN [sales_amount] END
Orders 2025        COUNTD(IF [year] = 2025 AND [is_sale] THEN [order_id] END)
Avg order value    SUM([Sales 2025]) / [Orders 2025]
Growth vs 2024     SUM([Sales 2025]) / SUM([Sales 2024]) - 1
Top 2 category?    RANK(SUM([sales_amount])) <= 2
Fri/Sat?           [day_of_week] = "Friday" OR [day_of_week] = "Saturday"
```

## Step 3. The five worksheets

**1. KPI tiles** (data source Orders). One worksheet per tile, or one sheet using Measure Values.
- Sales 2025: drag `Sales 2025` to Text. Format: Number (custom) `0.00,,"M"`.
- Orders 2025, Avg order value, Growth vs 2024 (format as % with 1 decimal): same way.
- Forecast Jan-Jun 2026 (data source `Actual_vs_Forecast`): create `H1 2026 forecast = IF [year] = 2026 THEN [forecast] END`, sum it, format `0,"k"`.
- Colour the sheet background `#EAF0F7`, hide the title and the field labels, fonts 24 pt bold for the number, 9 pt grey for the label.

**2. Monthly sales and forecast** (data source `Actual_vs_Forecast`). This is the main chart.
- Columns: `MONTH(month_start)` right-click > **Exact Date**, set to continuous.
- Rows: drag **Measure Values**. In the Measure Values card keep `actual`, `forecast`, `low`, `high`, `sales_last_year` and remove the rest.
- Marks: Line. Drag **Measure Names** onto Color and assign: actual `#2A6CB0`, forecast `#9E6B12`, low and high `#9E6B12` (thin), sales_last_year `#8A97A8`.
- Tableau cannot dash one measure and not another in this layout, so all lines stay solid. The forecast is told apart by colour and by the shaded start of 2026 (add a **Reference line** at 1 Jan 2026, dashed grey, labelled "Forecast starts"). Make the `low` and `high` lines thin and light by lowering their opacity on the colour legend.
- Number format on the axis: `0,"k"`. Title: *Monthly sales: November and December carry the year*.
- The Dec 2025 row repeats the actual value in `forecast`, `low` and `high` so the lines join without a gap.

**3. Category share** (data source Orders).
- Rows: `category`. Columns: `SUM(Sales 2025)`. Sort descending.
- Color: `Top 2 category?` (True = `#2A6CB0`, False = `#8A97A8`).
- Label: Show **Percent of Total**: right-click the pill > **Quick Table Calculation > Percent of Total**.
- Title: *Groceries + Household = about 62% of 2025 sales*.

**4. Busiest days** (data source `Weekday_2025`).
- Columns: `day_of_week`, sorted by `day_number` (right-click the field > **Sort > Field `day_number` Ascending**).
- Rows: `AVG(avg_daily_sales)`. Color: a calculated field `Fri/Sat?` (True blue, False grey). Labels on.

**5. Promotion effect** (optional, data source `Promo_uplift_2025`).
- Columns: `month`, Rows: `uplift_pct`, bars; label on. Title: *Promo days sold about 13% more per day (median)*.
- Add a text note in the dashboard: June is a four-day weekend promotion, so part of its +67% is the weekend.

## Step 4. Put it together

1. **New Dashboard**, size **Fixed, 1200 x 800** (renders the same everywhere).
2. Layout, top to bottom: title text > row of five KPI tiles > the monthly chart (full width) > category share (left) and busiest days (right).
3. Use **Layout containers** (Horizontal and Vertical) so spacing stays even. Set padding to 8.
4. Add a text box at the bottom: *Synthetic data created for portfolio purposes. Forecast range is 80%, based on a six-month backtest.*
5. Tooltips: edit each sheet's tooltip so it reads like a sentence, for example `<month_start>: sales of <value>`.
6. Hide worksheet titles you do not need and remove borders.

## Step 5. Publish and link it

1. **File > Save to Tableau Public As...** name it `Retail sales and forecast 2025`.
2. The browser opens the published page. Click **Share** and copy the link.
3. Paste the link into:
   - `README.md` of the repo, replacing `https://public.tableau.com/app/profile/YOUR-TABLEAU-PROFILE`
   - the project card on the portfolio site (add a "View dashboard" link)
4. In Tableau Public, set the dashboard to **show in your profile** and add a short description.
5. Take a screenshot of the finished dashboard and save it as `assets/thumbnails/01-retail-sales.png` if you want it on the site.

## Common problems

| Problem | Fix |
|---|---|
| Months show as Jan, Feb... without the year | Use **Exact Date** on `month_start`, not Month |
| A message says "N nulls" at the bottom right | Normal: actual is empty for 2026 and forecast is empty before Dec 2025. Right-click it > **Hide Indicator** |
| Weekday bars in alphabetical order | Sort by `day_number` |
| KPI shows a very long number | Edit the number format as above |
| The workbook will not publish | Tableau Public needs the data extract: choose **Extract** in the data source tab |
