-- 03_analysis_queries.sql  (MySQL 8)
-- The questions I asked of the stock data. Each query starts with "-- Q<number>".
-- Settings used (they are written into the view below; change them there):
--   as-of date 31 Dec 2025 | recent sales window = last 90 days (3 Oct - 31 Dec 2025)
--   minimum = 14 days of cover | overstock = more than 35 days | safety factor 1.65 (about 95% service)

USE grocery_inventory;

-- Q0 THE KEY VIEW: one row per product with stock on hand, average daily sales, days of cover and status.
--    Every query below reads from this view.
--    days of cover = stock on hand / average daily sales over the last 90 days
DROP VIEW IF EXISTS vw_stock_position;
CREATE VIEW vw_stock_position AS
WITH stock AS (
    SELECT product_code, SUM(qty_units) AS current_stock
    FROM stock_movements
    GROUP BY product_code
),
daily AS (                                   -- units sold per product per day in the window
    SELECT product_code, movement_date, -SUM(qty_units) AS units
    FROM stock_movements
    WHERE movement_type = 'Sale' AND movement_date BETWEEN '2025-10-03' AND '2025-12-31'
    GROUP BY product_code, movement_date
),
recent AS (
    SELECT product_code, SUM(units) AS units_90d, SUM(units * units) AS sum_sq
    FROM daily
    GROUP BY product_code
),
base AS (
    SELECT p.product_code, p.product_name, p.category, p.supplier_id, s.supplier_name, s.lead_time_days,
           p.pack_size, p.unit_cost, p.unit_price, p.shelf_life_days,
           st.current_stock,
           COALESCE(r.units_90d, 0)                           AS units_sold_90d,
           COALESCE(r.units_90d, 0) / 90.0                    AS avg_daily_sales,
           -- standard deviation of daily sales over the 90 days (days with no sale count as 0)
           SQRT(GREATEST((COALESCE(r.sum_sq, 0) - 90 * POWER(COALESCE(r.units_90d, 0) / 90.0, 2)) / 89.0, 0)) AS std_daily_sales,
           CASE WHEN COALESCE(r.units_90d, 0) = 0 THEN NULL
                ELSE ROUND(st.current_stock / (r.units_90d / 90.0), 1) END AS days_of_cover
    FROM products p
    JOIN suppliers s ON s.supplier_id = p.supplier_id
    JOIN stock st    ON st.product_code = p.product_code
    LEFT JOIN recent r ON r.product_code = p.product_code
)
SELECT base.*,
       CEIL(1.65 * std_daily_sales * SQRT(lead_time_days))                              AS safety_stock,
       CEIL(avg_daily_sales * lead_time_days + CEIL(1.65 * std_daily_sales * SQRT(lead_time_days))) AS reorder_point,
       current_stock * unit_cost                                                         AS stock_value,
       CASE WHEN days_of_cover IS NULL THEN 'No recent sales'
            WHEN days_of_cover < 14   THEN 'Below minimum'
            WHEN days_of_cover > 35   THEN 'Overstocked'
            ELSE 'OK' END                                                                AS status
FROM base;

-- Q1 How many products are in each status? (expect 27 below minimum, which is 9% of 300)
SELECT status, COUNT(*) AS products, ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM vw_stock_position
GROUP BY status
ORDER BY products;

-- Q2 The products that need ordering, most urgent first. Cover shorter than the supplier's lead time
--    means the product will run out BEFORE an order placed today can arrive.
SELECT product_code, product_name, category, supplier_name, lead_time_days, current_stock,
       ROUND(avg_daily_sales, 1) AS avg_daily_sales, days_of_cover,
       CASE WHEN days_of_cover < lead_time_days THEN 'Runs out before delivery' ELSE 'Order now' END AS action
FROM vw_stock_position
WHERE status = 'Below minimum'
ORDER BY days_of_cover;

-- Q3 Days of cover by category. Cover for a category = total stock / total daily sales (not an average of averages).
SELECT category,
       COUNT(*)                                          AS products,
       SUM(current_stock)                                AS stock_units,
       ROUND(SUM(current_stock) * 1.0 / SUM(avg_daily_sales), 1) AS days_of_cover,
       SUM(status = 'Below minimum')                     AS below_minimum,
       SUM(status = 'Overstocked')                       AS overstocked,
       ROUND(SUM(stock_value), 0)                        AS stock_value
FROM vw_stock_position
GROUP BY category
ORDER BY days_of_cover;

-- Q4 Cash tied up in overstock: stock above 35 days of cover, valued at cost
SELECT category,
       COUNT(*) AS overstocked_products,
       ROUND(SUM(FLOOR(current_stock - 35 * avg_daily_sales) * unit_cost), 0) AS excess_value
FROM vw_stock_position
WHERE status = 'Overstocked'
GROUP BY category
ORDER BY excess_value DESC;

-- Q5 Lead-time reorder point: average daily sales x lead time + safety stock.
--    Products at or below it should already have an order on the way.
SELECT product_code, product_name, supplier_name, lead_time_days, current_stock, reorder_point, days_of_cover
FROM vw_stock_position
WHERE current_stock <= reorder_point AND avg_daily_sales > 0
ORDER BY days_of_cover;

-- Q6 ABC classes by 2025 sales value: A = the products making the first 80% of sales, B = next 15%, C = last 5%
CREATE TEMPORARY TABLE tmp_abc AS
SELECT product_code, sales_value,
       ROUND(SUM(sales_value) OVER (ORDER BY sales_value DESC, product_code) * 100.0 / SUM(sales_value) OVER (), 1) AS cumulative_share_pct
FROM (
    SELECT m.product_code, -SUM(m.qty_units) * p.unit_price AS sales_value
    FROM stock_movements m JOIN products p ON p.product_code = m.product_code
    WHERE m.movement_type = 'Sale'
    GROUP BY m.product_code, p.unit_price
) t;

SELECT CASE WHEN cumulative_share_pct <= 80 THEN 'A' WHEN cumulative_share_pct <= 95 THEN 'B' ELSE 'C' END AS abc_class,
       COUNT(*) AS products, ROUND(SUM(sales_value), 0) AS sales_value
FROM tmp_abc
GROUP BY 1
ORDER BY 1;

-- Q7 Priority list: A-class products that are below the minimum (the ones that cost most in lost sales)
SELECT v.product_code, v.product_name, v.category, v.days_of_cover, v.lead_time_days, a.cumulative_share_pct
FROM vw_stock_position v
JOIN tmp_abc a ON a.product_code = v.product_code
WHERE v.status = 'Below minimum' AND a.cumulative_share_pct <= 80
ORDER BY v.days_of_cover;

-- Q8 Shrinkage: stock written off, valued at cost, by category and reason
SELECT p.category, m.reason, -SUM(m.qty_units) AS units, ROUND(-SUM(m.qty_units * p.unit_cost), 0) AS loss_value
FROM stock_movements m JOIN products p ON p.product_code = m.product_code
WHERE m.movement_type = 'Adjustment' AND m.qty_units < 0
GROUP BY p.category, m.reason
ORDER BY loss_value DESC;

-- Q9 Stock value at the end of each month. A product with no movement in a month still holds stock,
--    so I build a grid of every product x every month first, then add up the running total.
DROP VIEW IF EXISTS vw_month_end_stock_value;
CREATE VIEW vw_month_end_stock_value AS
WITH RECURSIVE months AS (
    SELECT DATE('2025-01-01') AS month_start
    UNION ALL
    SELECT month_start + INTERVAL 1 MONTH FROM months WHERE month_start < '2025-12-01'
),
net AS (
    SELECT product_code, DATE_FORMAT(movement_date, '%Y-%m-01') AS month_start, SUM(qty_units) AS net_units
    FROM stock_movements
    GROUP BY product_code, DATE_FORMAT(movement_date, '%Y-%m-01')
),
run AS (
    SELECT g.month_start, g.unit_cost,
           SUM(COALESCE(n.net_units, 0)) OVER (PARTITION BY g.product_code ORDER BY g.month_start) AS stock_end
    FROM (SELECT p.product_code, p.unit_cost, m.month_start FROM products p CROSS JOIN months m) g
    LEFT JOIN net n ON n.product_code = g.product_code AND n.month_start = g.month_start
)
SELECT month_start, ROUND(SUM(stock_end * unit_cost), 0) AS stock_value_month_end
FROM run
GROUP BY month_start;

SELECT * FROM vw_month_end_stock_value ORDER BY month_start;

-- Q10 Stock turnover: cost of goods sold / average stock value. Days of inventory = 365 / turnover.
SELECT ROUND(c.cogs, 0) AS cogs_2025, ROUND(a.avg_stock_value, 0) AS avg_stock_value,
       ROUND(c.cogs / a.avg_stock_value, 2) AS turnover_times,
       ROUND(365 / (c.cogs / a.avg_stock_value), 0) AS days_of_inventory
FROM (SELECT -SUM(m.qty_units * p.unit_cost) AS cogs
      FROM stock_movements m JOIN products p ON p.product_code = m.product_code WHERE m.movement_type = 'Sale') c
CROSS JOIN (SELECT AVG(stock_value_month_end) AS avg_stock_value FROM vw_month_end_stock_value) a;

-- Q11 Supplier view: how many products each supplier covers and how many of them are low
SELECT s.supplier_name, s.lead_time_days, COUNT(*) AS products,
       SUM(v.status = 'Below minimum') AS below_minimum,
       SUM(v.status = 'Below minimum' AND v.days_of_cover < v.lead_time_days) AS run_out_before_delivery
FROM vw_stock_position v JOIN suppliers s ON s.supplier_id = v.supplier_id
GROUP BY s.supplier_id, s.supplier_name, s.lead_time_days
ORDER BY below_minimum DESC;

-- Q12 What if the minimum were different? Number of products below 7, 10, 14, 21 and 28 days of cover
SELECT d.minimum_days, COUNT(v.product_code) AS products_below
FROM (SELECT 7 AS minimum_days UNION ALL SELECT 10 UNION ALL SELECT 14 UNION ALL SELECT 21 UNION ALL SELECT 28) d
LEFT JOIN vw_stock_position v ON v.days_of_cover < d.minimum_days
GROUP BY d.minimum_days
ORDER BY d.minimum_days;

-- Q13 Data quality checks. Every row of this result should show 0.
SELECT 'movements with no matching product' AS check_name, COUNT(*) AS problems
FROM stock_movements m LEFT JOIN products p ON p.product_code = m.product_code WHERE p.product_code IS NULL
UNION ALL
SELECT 'products with no supplier', COUNT(*) FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id WHERE s.supplier_id IS NULL
UNION ALL
SELECT 'products with negative stock', COUNT(*) FROM vw_stock_position WHERE current_stock < 0
UNION ALL
SELECT 'products without exactly one opening balance', COUNT(*)
FROM (SELECT p.product_code FROM products p LEFT JOIN stock_movements m ON m.product_code = p.product_code AND m.movement_type = 'Opening'
      GROUP BY p.product_code HAVING COUNT(m.movement_id) <> 1) x
UNION ALL
SELECT 'sales recorded as positive quantities', COUNT(*) FROM stock_movements WHERE movement_type = 'Sale' AND qty_units > 0
UNION ALL
SELECT 'movements dated outside 2025', COUNT(*) FROM stock_movements WHERE YEAR(movement_date) <> 2025;

-- Q14 One flat table for Tableau / Excel: the stock position view
SELECT * FROM vw_stock_position;
