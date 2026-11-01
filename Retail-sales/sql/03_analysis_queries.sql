-- 03_analysis_queries.sql  (MySQL 8)
-- The questions I asked of the clean data. Each query starts with "-- Q<number>".
-- "Sales" always means status = 'Completed' (is_sale = 1). Cancelled and returned orders are not sales.

USE retail_sales;

-- Q1 Monthly sales, orders and average order value (2024 and 2025)
SELECT month_start,
       COUNT(*)                        AS orders,
       ROUND(SUM(total_amount), 2)     AS sales,
       ROUND(AVG(total_amount), 2)     AS avg_order_value
FROM orders
WHERE is_sale = 1
GROUP BY month_start
ORDER BY month_start;

-- Q2 Year-on-year growth for each month of 2025 (LAG looks at the same month one year earlier)
SELECT month_start, sales, sales_last_year,
       ROUND((sales / sales_last_year - 1) * 100, 1) AS yoy_growth_pct
FROM (
    SELECT month_start, year, month,
           SUM(total_amount) AS sales,
           LAG(SUM(total_amount)) OVER (PARTITION BY month ORDER BY year) AS sales_last_year
    FROM orders
    WHERE is_sale = 1
    GROUP BY month_start, year, month
) t
WHERE year = 2025
ORDER BY month_start;

-- Q3 Sales share by category, 2025 (the window function totals all categories on every row)
SELECT category,
       ROUND(SUM(total_amount), 2) AS sales,
       ROUND(SUM(total_amount) / SUM(SUM(total_amount)) OVER () * 100, 1) AS share_pct
FROM orders
WHERE is_sale = 1 AND year = 2025
GROUP BY category
ORDER BY sales DESC;

-- Q4 Category sales by month, 2025 (one column per category using SUM + CASE)
SELECT month,
       ROUND(SUM(CASE WHEN category = 'Groceries'     THEN total_amount ELSE 0 END), 0) AS groceries,
       ROUND(SUM(CASE WHEN category = 'Household'     THEN total_amount ELSE 0 END), 0) AS household,
       ROUND(SUM(CASE WHEN category = 'Beverages'     THEN total_amount ELSE 0 END), 0) AS beverages,
       ROUND(SUM(CASE WHEN category = 'Dairy & Eggs'  THEN total_amount ELSE 0 END), 0) AS dairy_eggs,
       ROUND(SUM(CASE WHEN category = 'Snacks'        THEN total_amount ELSE 0 END), 0) AS snacks,
       ROUND(SUM(CASE WHEN category = 'Personal Care' THEN total_amount ELSE 0 END), 0) AS personal_care
FROM orders
WHERE is_sale = 1 AND year = 2025
GROUP BY month
ORDER BY month;

-- Q5 Product ranking with ABC class, 2025 (A = products making the first 80% of sales)
SELECT product_code, product_name, category, sales, cumulative_share_pct,
       CASE WHEN cumulative_share_pct <= 80 THEN 'A'
            WHEN cumulative_share_pct <= 95 THEN 'B' ELSE 'C' END AS abc_class
FROM (
    SELECT product_code, product_name, category,
           ROUND(SUM(total_amount), 2) AS sales,
           ROUND(SUM(SUM(total_amount)) OVER (ORDER BY SUM(total_amount) DESC)
                 / SUM(SUM(total_amount)) OVER () * 100, 1) AS cumulative_share_pct
    FROM orders
    WHERE is_sale = 1 AND year = 2025
    GROUP BY product_code, product_name, category
) t
ORDER BY sales DESC;

-- Q6 Average sales per day of the week, 2025 (first total each date, then average those totals)
SELECT day_of_week, ROUND(AVG(daily_sales), 0) AS avg_daily_sales
FROM (
    SELECT order_date, day_of_week, SUM(total_amount) AS daily_sales
    FROM orders
    WHERE is_sale = 1 AND year = 2025
    GROUP BY order_date, day_of_week
) d
GROUP BY day_of_week
ORDER BY FIELD(day_of_week, 'Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday');

-- Q7 Did promotions lift sales? Average daily sales on promo days vs normal days, within the same month.
-- A day is a promo day if it falls inside any promotion window.
WITH RECURSIVE calendar AS (
    SELECT DATE('2025-01-01') AS d
    UNION ALL
    SELECT d + INTERVAL 1 DAY FROM calendar WHERE d < '2025-12-31'
),
daily AS (
    SELECT c.d, MONTH(c.d) AS month,
           EXISTS (SELECT 1 FROM promotions p WHERE c.d BETWEEN p.start_date AND p.end_date) AS is_promo_day,
           COALESCE(SUM(o.total_amount), 0) AS sales
    FROM calendar c
    LEFT JOIN orders o ON o.order_date = c.d AND o.is_sale = 1
    GROUP BY c.d
)
SELECT month,
       ROUND(AVG(CASE WHEN is_promo_day = 0 THEN sales END), 0) AS avg_daily_normal,
       ROUND(AVG(CASE WHEN is_promo_day = 1 THEN sales END), 0) AS avg_daily_promo,
       ROUND((AVG(CASE WHEN is_promo_day = 1 THEN sales END) /
              AVG(CASE WHEN is_promo_day = 0 THEN sales END) - 1) * 100, 1) AS uplift_pct
FROM daily
GROUP BY month
HAVING SUM(is_promo_day) > 0
ORDER BY month;

-- Q8 Cancelled and returned orders as a share of all orders, by month, 2025
SELECT month,
       COUNT(*) AS all_orders,
       ROUND(SUM(status = 'Cancelled') * 100.0 / COUNT(*), 1) AS cancelled_pct,
       ROUND(SUM(status = 'Returned') * 100.0 / COUNT(*), 1) AS returned_pct
FROM orders
WHERE year = 2025
GROUP BY month
ORDER BY month;

-- Q9 Sales by customer area, 2025 (joins orders to customers; walk-ins shown as Unknown)
SELECT c.area, COUNT(*) AS orders, ROUND(SUM(o.total_amount), 0) AS sales
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.is_sale = 1 AND o.year = 2025
GROUP BY c.area
ORDER BY sales DESC;

-- Q10 Data quality checks. Every row of this result should show 0.
SELECT 'orders with no matching product'  AS check_name, COUNT(*) AS problems
FROM orders o LEFT JOIN products p ON p.product_code = o.product_code WHERE p.product_code IS NULL
UNION ALL
SELECT 'orders with no matching customer', COUNT(*)
FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id WHERE c.customer_id IS NULL
UNION ALL
SELECT 'orders with zero or negative total', COUNT(*) FROM orders WHERE total_amount <= 0
UNION ALL
SELECT 'order category differs from product table', COUNT(*)
FROM orders o JOIN products p ON p.product_code = o.product_code WHERE p.category <> o.category
UNION ALL
SELECT 'orders dated outside 2024-2025', COUNT(*) FROM orders WHERE year NOT IN (2024, 2025);

-- Q11 One flat view for Tableau / Excel: every order with product and customer details attached
DROP VIEW IF EXISTS vw_orders_for_tableau;
CREATE VIEW vw_orders_for_tableau AS
SELECT o.order_id, o.order_date, o.month_start, o.year, o.month, o.day_of_week,
       o.category, o.product_name, o.quantity, o.unit_price, o.discount_pct, o.total_amount,
       o.payment_method, o.channel, o.promo_code, o.is_promo, o.status, o.is_sale,
       c.area AS customer_area, o.customer_id
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id;
