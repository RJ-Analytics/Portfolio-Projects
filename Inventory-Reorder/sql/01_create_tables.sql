-- 01_create_tables.sql  (MySQL 8)
-- The data model: three linked tables.
--
--   suppliers (1) ----< (many) products (1) ----< (many) stock_movements
--
-- stock_movements is the ledger: every receipt, sale, adjustment and the opening balance is ONE row.
-- Stock on hand is never typed in. It is the sum of a product's movements (receipts are +, sales are -).
--
-- Primary key  = the column that identifies each row (never repeats, never empty)
-- Foreign key  = a column that must match a primary key in another table, so a movement can never
--                point at a product that does not exist, and a product can never point at a missing supplier.

CREATE DATABASE IF NOT EXISTS grocery_inventory CHARACTER SET utf8mb4;
USE grocery_inventory;

DROP VIEW  IF EXISTS vw_stock_position;
DROP VIEW  IF EXISTS vw_month_end_stock_value;
DROP TABLE IF EXISTS stock_movements;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS suppliers;

CREATE TABLE suppliers (
    supplier_id         INT           NOT NULL,
    supplier_name       VARCHAR(60)   NOT NULL,
    city                VARCHAR(30)   NOT NULL,
    lead_time_days      TINYINT       NOT NULL,   -- days from ordering to delivery
    payment_terms_days  SMALLINT      NOT NULL,
    delivery_days       VARCHAR(40)   NOT NULL,
    PRIMARY KEY (supplier_id)
);

CREATE TABLE products (
    product_code     VARCHAR(10)   NOT NULL,
    product_name     VARCHAR(80)   NOT NULL,
    category         VARCHAR(30)   NOT NULL,
    supplier_id      INT           NOT NULL,
    pack_size        SMALLINT      NOT NULL,      -- units in one carton
    unit_cost        DECIMAL(10,2) NOT NULL,      -- UGX per unit
    unit_price       DECIMAL(10,2) NOT NULL,
    shelf_life_days  SMALLINT      NOT NULL,
    PRIMARY KEY (product_code),
    FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id),
    INDEX idx_category (category)
);

CREATE TABLE stock_movements (
    movement_id    VARCHAR(10)   NOT NULL,
    movement_date  DATE          NOT NULL,
    product_code   VARCHAR(10)   NOT NULL,
    movement_type  VARCHAR(12)   NOT NULL,        -- Opening / Receipt / Sale / Adjustment
    qty_units      INT           NOT NULL,        -- in UNITS, signed: sales are negative
    unit_cost      DECIMAL(10,2) NULL,
    reference      VARCHAR(20)   NULL,
    reason         VARCHAR(20)   NULL,            -- adjustments only: Expiry, Damage, Missing, Count correction, Unspecified
    PRIMARY KEY (movement_id),
    FOREIGN KEY (product_code) REFERENCES products (product_code),
    INDEX idx_product_date (product_code, movement_date),
    INDEX idx_type_date (movement_type, movement_date)
);
