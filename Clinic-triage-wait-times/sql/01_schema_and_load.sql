-- ============================================================================
-- 01  Schema and load  (MySQL 8.0+)
--   mysql --local-infile=1 -u <user> -p < sql/01_schema_and_load.sql      (run from the project root)
-- Inputs come from  python src/03_export_sql_ready.py  (NULL written as \N)
-- ============================================================================
CREATE DATABASE IF NOT EXISTS clinic_waits CHARACTER SET utf8mb4;
USE clinic_waits;
DROP VIEW  IF EXISTS v_weekly_dashboard;
DROP TABLE IF EXISTS visits, daily_staffing;

CREATE TABLE daily_staffing (
  visit_date     DATE PRIMARY KEY,
  doctors        INT NOT NULL,                 -- doctors on duty that day
  doctors_filled TINYINT NOT NULL,             -- 1 = roster row was missing and the usual value was used
  visits         INT NOT NULL
);

CREATE TABLE visits (                           -- one row per visit, cleaned by python/01_clean_register.py
  visit_id          CHAR(7) PRIMARY KEY,
  visit_date        DATE NOT NULL,
  week              INT  NOT NULL,              -- study week, Monday start, 1..39
  dow               INT  NOT NULL,              -- 0 = Monday
  post              TINYINT NOT NULL,           -- 1 from the first Monday of the new triage rule (week 19)
  arrival_type      VARCHAR(8) NOT NULL,        -- Booked | Walk-in
  triage_cat        VARCHAR(14),                -- Urgent | Fast-track | Standard | Not recorded (field only exists after the rule)
  age_group         VARCHAR(6),
  sex               VARCHAR(7),
  reason            VARCHAR(20),
  arrival_min       DECIMAL(6,1),               -- minutes since midnight
  seen_min          DECIMAL(6,1),               -- NULL when the patient left before being seen
  wait_min          DECIMAL(6,1),               -- seen_min - arrival_min; NULL when left before seen
  left_before_seen  TINYINT NOT NULL,
  time_to_leave_min DECIMAL(6,1),               -- for those who left unseen: minutes from arrival to leaving
  type_inferred     TINYINT NOT NULL,
  doctors           INT NOT NULL,               -- doctors on duty that day
  KEY ix_week_type (week, arrival_type),
  KEY ix_date (visit_date)
);

LOAD DATA LOCAL INFILE 'data/sql_ready/daily_staffing.csv' INTO TABLE daily_staffing
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;
LOAD DATA LOCAL INFILE 'data/sql_ready/visits.csv' INTO TABLE visits
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

SELECT 'visits' AS tbl, COUNT(*) AS n FROM visits UNION ALL SELECT 'daily_staffing', COUNT(*) FROM daily_staffing;   -- 18,520 and 229
