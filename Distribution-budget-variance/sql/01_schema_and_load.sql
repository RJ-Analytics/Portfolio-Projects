-- ============================================================================
-- 01  Schema and load  (MySQL 8.0+)
-- Run from the project root so the relative paths resolve:
--   mysql --local-infile=1 -u <user> -p < sql/01_schema_and_load.sql
-- Inputs are written by:  python src/09_export_sql_ready.py   (NULL is written as \N)
-- ============================================================================
CREATE DATABASE IF NOT EXISTS distribution_finance CHARACTER SET utf8mb4;
USE distribution_finance;

DROP VIEW  IF EXISTS v_opex_variance, v_pnl_monthly, v_actual_spread;
DROP TABLE IF EXISTS gl_lines, budget_monthly, drivers, budget_lines, accounts, depots;

CREATE TABLE depots (
  depot_id   CHAR(3) PRIMARY KEY,
  depot_name VARCHAR(40) NOT NULL,
  region     VARCHAR(20)
);

CREATE TABLE budget_lines (
  budget_line_id  VARCHAR(10) PRIMARY KEY,
  budget_line     VARCHAR(60) NOT NULL,
  section         VARCHAR(20) NOT NULL,        -- Revenue | Cost of sales | Operating expense
  cost_group      VARCHAR(30),
  behaviour       VARCHAR(10) NOT NULL,        -- Fixed | Variable | Lump sum | Phased
  driver          VARCHAR(20),                 -- cases_sold | net_sales_ugx | fuel_litres | delivery_km
  timing_eligible CHAR(1) NOT NULL             -- Y for lump-sum and phased lines
);

CREATE TABLE accounts (
  account_code INT PRIMARY KEY,
  account_name VARCHAR(60) NOT NULL,
  account_type VARCHAR(20) NOT NULL
);

CREATE TABLE gl_lines (                         -- cleaned ledger (python steps 1-4 already applied)
  journal_id          VARCHAR(16)   NOT NULL,
  line_no             INT           NOT NULL,
  posting_date        DATE          NOT NULL,
  period              CHAR(7)       NOT NULL,   -- accounting month, YYYY-MM
  fiscal_year         INT           NOT NULL,
  journal_type        VARCHAR(4),
  account_code        INT           NOT NULL,
  report_section      VARCHAR(20)   NOT NULL,
  budget_line_id      VARCHAR(10),
  depot_id            CHAR(3)       NOT NULL,   -- UNA = no depot could be found
  narration           VARCHAR(160),
  debit_ugx           DECIMAL(18,2) NOT NULL,
  credit_ugx          DECIMAL(18,2) NOT NULL,
  pnl_amount_ugx      DECIMAL(18,2),            -- revenue = credit - debit ; costs = debit - credit
  flag_missing_contra TINYINT       NOT NULL,
  flag_period_shift   TINYINT       NOT NULL,
  reclass_method      VARCHAR(30),
  depot_method        VARCHAR(30),
  PRIMARY KEY (journal_id, line_no),
  KEY ix_gl_period (period, depot_id, budget_line_id)
);

CREATE TABLE budget_monthly (
  fiscal_year    INT           NOT NULL,
  period         CHAR(7)       NOT NULL,
  depot_id       CHAR(3)       NOT NULL,
  budget_line_id VARCHAR(10)   NOT NULL,
  budget_ugx     DECIMAL(18,2) NOT NULL,
  PRIMARY KEY (period, depot_id, budget_line_id)
);

CREATE TABLE drivers (                          -- quantities behind variable lines
  period     CHAR(7)       NOT NULL,
  depot_id   CHAR(3)       NOT NULL,
  driver     VARCHAR(20)   NOT NULL,
  budget_qty DECIMAL(18,3),
  actual_qty DECIMAL(18,3),
  PRIMARY KEY (period, depot_id, driver)
);

LOAD DATA LOCAL INFILE 'data/sql_ready/depots.csv' INTO TABLE depots
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;
LOAD DATA LOCAL INFILE 'data/sql_ready/budget_lines.csv' INTO TABLE budget_lines
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;
LOAD DATA LOCAL INFILE 'data/sql_ready/accounts.csv' INTO TABLE accounts
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;
LOAD DATA LOCAL INFILE 'data/sql_ready/gl_lines.csv' INTO TABLE gl_lines
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;
LOAD DATA LOCAL INFILE 'data/sql_ready/budget_monthly.csv' INTO TABLE budget_monthly
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;
LOAD DATA LOCAL INFILE 'data/sql_ready/drivers.csv' INTO TABLE drivers
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

-- Row counts to confirm the load: gl_lines 38,878 | budget_monthly 2,866 | drivers 864
SELECT 'gl_lines' AS tbl, COUNT(*) AS n FROM gl_lines
UNION ALL SELECT 'budget_monthly', COUNT(*) FROM budget_monthly
UNION ALL SELECT 'drivers', COUNT(*) FROM drivers;
