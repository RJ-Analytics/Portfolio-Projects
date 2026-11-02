# Building the dashboard in Tableau Public

Tableau Public cannot connect to MySQL, so use the Excel export: `data/output/tableau_inventory_data.xlsx`.
Tableau Public is free and publishes to the web, so only use this synthetic data.

## 1. Connect
Connect → Microsoft Excel → pick `tableau_inventory_data.xlsx`. Sheets: Stock_Position, Category_Cover, Below_Minimum, Monthly_Stock, Shrinkage, Supplier_Summary, ABC_Summary.
Drag **Stock_Position** onto the canvas. Use the other sheets as separate data sources (no joins needed).

## 2. Calculated fields (on Stock_Position)
```
Status Colour   = [status]            // use as Color on the marks
Cover Gap       = [days_of_cover] - 14
Is Low          = IF [status] = "Below minimum" THEN 1 ELSE 0 END
Is Overstocked  = IF [status] = "Overstocked" THEN 1 ELSE 0 END
```
Set the status colours by hand: Below minimum **#B5402F**, Overstocked **#9E6B12**, OK **#2A6CB0**, No recent sales **#8A97A8**.

## 3. Sheets
| Sheet | Build |
|---|---|
| KPI tiles | SUM(Is Low) → 27; SUM(Is Overstocked) → 153; SUM(excess_value); SUM(suggested_order_cost) |
| Days of cover by category | Category_Cover: category on Rows, days_of_cover on Columns; add a reference line at 14 (minimum) and 35 (overstock) |
| Below-minimum list | Below_Minimum: product_name on Rows, days_of_cover as bars, coloured by abc_class; sort ascending |
| Overstock cash | Category_Cover: category vs excess_value, brass |
| Lead-time risk | Stock_Position scatter: days_of_cover (x) vs lead_time_days (y); a line y = x marks "runs out before delivery" (points where cover < lead time) |
| Month-end stock value | Monthly_Stock: month_start line, stock_value_month_end |
| Shrinkage | Shrinkage: category vs loss_value, stacked by reason |

## 4. Dashboard
Size: Automatic or 1200 × 800. Top row: 4 KPI tiles. Middle: Days of cover by category (left), Below-minimum list (right). Bottom: Overstock cash, Lead-time risk, Shrinkage. Add a **category filter** that applies to all sheets, and set a tooltip on the below-minimum list showing supplier, lead time, current stock and suggested order units.

Match the layout in `images/dashboard_preview.png` (a Python mock-up, not a Tableau screenshot).

## 5. Publish
File → Save to Tableau Public As… → name it "Inventory & Reorder Analysis". Copy the link into your portfolio card and the README.
Check after publishing: KPI tiles must read 27 below minimum and 153 overstocked.
