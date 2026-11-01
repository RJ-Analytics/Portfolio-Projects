-- 01_create_tables.sql  (MySQL 8)
-- The data model: four linked tables.
--
--   products (1) ----< (many) orders (many) >---- (1) customers
--   promotions: a small look-up table of promo windows, joined to orders by promo_code or by date
--
-- Primary key  = the column that identifies each row (no repeats, never empty)
-- Foreign key  = a column that must match a primary key in another table. MySQL then refuses
--                an order for a product or customer that does not exist.

CREATE DATABASE IF NOT EXISTS retail_sales CHARACTER SET utf8mb4;
USE retail_sales;

DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS promotions;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS products;

CREATE TABLE products (
    product_code  VARCHAR(10)   NOT NULL,
    product_name  VARCHAR(60)   NOT NULL,
    category      VARCHAR(30)   NOT NULL,
    list_price    DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (product_code)
);

CREATE TABLE customers (
    customer_id   VARCHAR(10)   NOT NULL,
    join_date     DATE          NULL,
    area          VARCHAR(30)   NOT NULL,
    PRIMARY KEY (customer_id)
);

CREATE TABLE promotions (
    promo_code    VARCHAR(15)   NOT NULL,
    promo_name    VARCHAR(40)   NOT NULL,
    start_date    DATE          NOT NULL,
    end_date      DATE          NOT NULL,
    category      VARCHAR(30)   NOT NULL,   -- a category name, or 'All'
    discount_pct  DECIMAL(5,2)  NOT NULL,
    PRIMARY KEY (promo_code, start_date)    -- the same promo runs once a year
);

CREATE TABLE orders (
    order_id        VARCHAR(20)   NOT NULL,
    order_date      DATE          NOT NULL,
    year            SMALLINT      NOT NULL,
    month           TINYINT       NOT NULL,
    month_start     DATE          NOT NULL,
    day_of_week     VARCHAR(10)   NOT NULL,
    customer_id     VARCHAR(10)   NOT NULL,
    product_code    VARCHAR(10)   NOT NULL,
    product_name    VARCHAR(60)   NOT NULL,
    category        VARCHAR(30)   NOT NULL,
    quantity        INT           NOT NULL,
    unit_price      DECIMAL(10,2) NOT NULL,
    discount_pct    DECIMAL(5,2)  NOT NULL,
    total_amount    DECIMAL(12,2) NOT NULL,
    payment_method  VARCHAR(20)   NOT NULL,
    channel         VARCHAR(15)   NOT NULL,
    promo_code      VARCHAR(15)   NOT NULL,
    is_promo        TINYINT(1)    NOT NULL,
    status          VARCHAR(12)   NOT NULL,   -- Completed / Cancelled / Returned
    is_sale         TINYINT(1)    NOT NULL,   -- 1 only for Completed
    estimated_row   TINYINT(1)    NOT NULL,   -- 1 = quantity was estimated during cleaning
    PRIMARY KEY (order_id),
    FOREIGN KEY (product_code) REFERENCES products (product_code),
    FOREIGN KEY (customer_id)  REFERENCES customers (customer_id),
    INDEX idx_date (order_date),
    INDEX idx_category (category)
);
