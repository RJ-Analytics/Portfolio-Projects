-- 02_load_data.sql  (MySQL 8)
-- Loads the CLEAN csv files from data/clean/. Load the parent tables first, then orders.
--
-- If you get "Loading local data is disabled":
--   * start the client with:  mysql --local-infile=1 -u root -p
--   * or run:                 SET GLOBAL local_infile = 1;
-- Change the folder in each path to wherever you saved the project.
-- In MySQL Workbench you can instead right-click a table > Table Data Import Wizard.

USE retail_sales;

LOAD DATA LOCAL INFILE 'data/clean/products_clean.csv'
INTO TABLE products FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/clean/customers_clean.csv'
INTO TABLE customers FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES;

-- the cleaning step gave unnamed buyers the ID WALK-IN, so the foreign key needs a matching row
INSERT INTO customers (customer_id, join_date, area) VALUES ('WALK-IN', NULL, 'Unknown');

LOAD DATA LOCAL INFILE 'data/clean/promotions_clean.csv'
INTO TABLE promotions FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES;

-- the csv writes True/False for flag columns; convert them to 1/0 while loading
LOAD DATA LOCAL INFILE 'data/clean/orders_clean.csv'
INTO TABLE orders FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES
(order_id, order_date, year, month, month_start, day_of_week, customer_id, product_code, product_name,
 category, quantity, unit_price, discount_pct, total_amount, payment_method, channel, promo_code,
 @is_promo, status, @is_sale, @estimated_row)
SET is_promo = (@is_promo = 'True'), is_sale = (@is_sale = 'True'), estimated_row = (@estimated_row = 'True');

-- quick check: expect 8,400 completed orders in 2025
SELECT year, COUNT(*) AS completed_orders FROM orders WHERE is_sale = 1 GROUP BY year;
