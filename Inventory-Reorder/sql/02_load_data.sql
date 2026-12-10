-- 02_load_data.sql  (MySQL 8)
-- Loads the CLEAN csv files from data/clean/. Parents first (suppliers, products), then the ledger.
--
-- If you get "Loading local data is disabled":
--   * start the client with:  mysql --local-infile=1 -u root -p
--   * or run:                 SET GLOBAL local_infile = 1;
-- Change the folder in each path to where you saved the project.
-- In MySQL Workbench you can instead right-click a table > Table Data Import Wizard.

USE grocery_inventory;

LOAD DATA LOCAL INFILE 'data/clean/suppliers_clean.csv'
INTO TABLE suppliers FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/clean/products_clean.csv'
INTO TABLE products FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES;

-- blank cells in the csv should become NULL, not an empty string
LOAD DATA LOCAL INFILE 'data/clean/stock_movements_clean.csv'
INTO TABLE stock_movements FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 LINES
(movement_id, movement_date, product_code, movement_type, qty_units, @unit_cost, @reference, @reason)
SET unit_cost = NULLIF(@unit_cost, ''), reference = NULLIF(@reference, ''), reason = NULLIF(@reason, '');

-- quick check: expect 12 suppliers, 300 products, 114,696 movements (the number depends on the generator run)
SELECT (SELECT COUNT(*) FROM suppliers) AS suppliers, (SELECT COUNT(*) FROM products) AS products,
       (SELECT COUNT(*) FROM stock_movements) AS movements;
