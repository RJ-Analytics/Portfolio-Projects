-- ============================================================================
-- 01  Schema + load  (MySQL 8.0+)
-- Run from the repo root so the relative paths below resolve:
--   mysql --local-infile=1 -u <user> -p < sql/01_schema_and_load.sql
-- Prerequisite: python src/07_export_sql_ready.py   (creates data/sql_ready/*.csv)
-- ============================================================================
CREATE DATABASE IF NOT EXISTS retail_coop CHARACTER SET utf8mb4;
USE retail_coop;
SET GLOBAL local_infile = 1;

DROP TABLE IF EXISTS transaction_items;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS members;
DROP TABLE IF EXISTS campaigns;
DROP TABLE IF EXISTS stores;

CREATE TABLE stores (
  store_id        CHAR(4)      PRIMARY KEY,
  store_name      VARCHAR(40)  NOT NULL,
  district        VARCHAR(30),
  region          VARCHAR(20),
  store_type      VARCHAR(20),
  floor_area_sqm  INT,
  opened_date     DATE,
  latitude        DECIMAL(8,4),
  longitude       DECIMAL(8,4)
);

CREATE TABLE campaigns (
  campaign_id     CHAR(5)      PRIMARY KEY,
  campaign_name   VARCHAR(60),
  voucher_code    VARCHAR(20)  UNIQUE,
  campaign_type   VARCHAR(20),
  start_date      DATE,
  end_date        DATE NULL,
  discount_type   VARCHAR(10),
  discount_value  DECIMAL(5,2),
  channel         VARCHAR(40)
);

CREATE TABLE members (
  member_id              CHAR(6)     PRIMARY KEY,
  gender                 CHAR(7),
  district               VARCHAR(30),
  home_store_id          CHAR(4),
  join_date              DATE NULL,           -- repaired in Python (blank / after first purchase)
  join_channel           VARCHAR(20),
  referred_by_member_id  CHAR(6) NULL,
  household_size         DECIMAL(4,1) NULL,
  membership_tier        VARCHAR(10),
  marketing_opt_in       TINYINT NULL,
  crm_status_raw         VARCHAR(10),
  age_at_2025_end        DECIMAL(5,1) NULL,
  FOREIGN KEY (home_store_id) REFERENCES stores(store_id)
);

-- member_id is deliberately NOT a foreign key: 496 till sales carry IDs that do not exist
-- in members (orphans) and we want to find them with an anti-join, not have the load fail.
CREATE TABLE transactions (
  transaction_id    CHAR(9)      PRIMARY KEY,
  member_id         CHAR(6) NULL,              -- as recorded at the till
  member_id_valid   CHAR(6) NULL,              -- NULL when anonymous or orphan
  store_id          CHAR(4)      NOT NULL,
  txn_datetime      DATETIME     NOT NULL,
  txn_date          DATE         NOT NULL,
  items_count       INT,
  basket_value_ugx  BIGINT,
  discount_ugx      BIGINT,
  payment_method    VARCHAR(20),
  voucher_code      VARCHAR(20),
  reconcile_flag    TINYINT,
  odd_hours_flag    TINYINT,
  FOREIGN KEY (store_id) REFERENCES stores(store_id),
  INDEX idx_member_date (member_id_valid, txn_date),
  INDEX idx_date (txn_date)
);

CREATE TABLE transaction_items (
  transaction_id   CHAR(9),
  line_no          INT,
  category         VARCHAR(30),
  quantity         INT,
  line_amount_ugx  BIGINT,
  PRIMARY KEY (transaction_id, line_no),
  FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id)
);

LOAD DATA LOCAL INFILE 'data/sql_ready/stores.csv' INTO TABLE stores
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/sql_ready/campaigns.csv' INTO TABLE campaigns
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (campaign_id, campaign_name, voucher_code, campaign_type, start_date, @end, discount_type, discount_value, channel)
  SET end_date = NULLIF(@end, '');

LOAD DATA LOCAL INFILE 'data/sql_ready/members.csv' INTO TABLE members
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/sql_ready/transactions.csv' INTO TABLE transactions
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/sql_ready/transaction_items.csv' INTO TABLE transaction_items
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

-- Row-count sanity check (expected: 8, 9, 12400, 165031, 514071)
SELECT 'stores' t, COUNT(*) n FROM stores UNION ALL SELECT 'campaigns', COUNT(*) FROM campaigns
UNION ALL SELECT 'members', COUNT(*) FROM members UNION ALL SELECT 'transactions', COUNT(*) FROM transactions
UNION ALL SELECT 'transaction_items', COUNT(*) FROM transaction_items;
