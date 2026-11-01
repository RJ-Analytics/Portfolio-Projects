# Data dictionary

All data is synthetic. Amounts have no currency symbol (the same as on my portfolio dashboard).

## data/raw/sales_orders_raw.csv (what the till system exported, 17,446 rows)
| Column | What it should hold | What was wrong with it |
|---|---|---|
| Order ID | `ORD-2025-00123` | lowercase, missing hyphen, repeated rows |
| Order Date | a date | five different formats, including Excel serial numbers |
| Cust ID | `C0123` or blank for walk-ins | `c123`, `123`, `C-0123`, `N/A`, `walk-in`, `-`, blank |
| Product Code | `GRO004` | lowercase or blank |
| Product | product name | different case, extra spaces |
| Category | one of six categories | about 40 different spellings, some blank |
| Qty | whole number | `3 pcs`, blank |
| Unit Price | price per unit | blank, `$` signs, commas, some 10x too high |
| Discount | percent off | `10%`, `10`, `0.10`, blank |
| Total | amount paid | blank, text with commas |
| Payment | Cash, Mobile Money, Card | `MM`, `momo`, `cash `, `Visa/Card` |
| Channel | In-store, WhatsApp, Online | `whatsapp`, `WA`, `Web`, `Instore` |
| Promo | promotion code or blank | |
| Status | Completed, Cancelled, Returned | `Done`, `Canceled`, `COMPLETED` |

Also in data/raw: `products_raw.csv` (57 rows, one repeated), `customers_raw.csv` (1,800 customers), `promotions.csv` (14 promotion windows).

## data/clean/orders_clean.csv (16,843 rows, one row per order)
| Column | Meaning |
|---|---|
| order_id | unique, `ORD-YYYY-NNNNN` (cancelled/returned orders have an `X` in the number) |
| order_date, year, month, month_start, day_of_week | the date and parts of it |
| customer_id | `C0001`-`C1800`, or `WALK-IN` |
| product_code, product_name, category | taken from the product table |
| quantity, unit_price, discount_pct, total_amount | numbers; total_amount = what the customer paid |
| payment_method, channel | standard labels |
| promo_code, is_promo | `NONE` when no promotion applied |
| status | Completed, Cancelled or Returned |
| is_sale | True only for Completed. **Sales always means is_sale = True** |
| estimated_row | True when quantity had to be estimated (8 rows in total, 6 in 2025) |

## data/output
| File | Content |
|---|---|
| monthly_sales.csv | orders, sales, average order value and growth for each month |
| category_summary_2025.csv | sales and share per category |
| product_ranking_2025.csv | every product ranked, with ABC class |
| sales_by_weekday_2025.csv | average sales per day of the week |
| promo_uplift_2025.csv | promo days vs normal days, by month |
| backtest_results.csv, backtest_detail.csv | the forecast method comparison |
| forecast_h1_2026.csv | forecast, 80% range and cautious scenario |
| kpis.csv | headline numbers quoted in the README |
| tableau_data.xlsx | every table above in one workbook for Tableau Public |
| tableau_orders.csv, tableau_actual_vs_forecast.csv | the same two main tables as csv |
