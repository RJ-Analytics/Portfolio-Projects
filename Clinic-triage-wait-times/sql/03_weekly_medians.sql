-- ============================================================================
-- 03  Weekly median wait by arrival type  (MySQL 8.0+)
-- MySQL has no MEDIAN(): rank the waits inside each group with ROW_NUMBER() and average the middle one or two rows.
-- Patients who left before being seen have no wait and are excluded here (see sql/04 for how many there are).
-- ============================================================================
USE clinic_waits;

CREATE OR REPLACE VIEW v_weekly_medians AS
WITH seen AS (
  SELECT week, arrival_type, wait_min FROM visits WHERE wait_min IS NOT NULL
  UNION ALL
  SELECT week, 'All' AS arrival_type, wait_min FROM visits WHERE wait_min IS NOT NULL
),
ranked AS (
  SELECT week, arrival_type, wait_min,
         ROW_NUMBER() OVER (PARTITION BY week, arrival_type ORDER BY wait_min) AS rn,
         COUNT(*)     OVER (PARTITION BY week, arrival_type)                   AS cnt
  FROM seen
)
SELECT week, arrival_type, AVG(wait_min) AS median_wait_min, MAX(cnt) AS n_seen
FROM ranked
WHERE rn IN (FLOOR((cnt + 1) / 2), FLOOR(cnt / 2) + 1)
GROUP BY week, arrival_type;

-- A. The weekly table the dashboard and the R bootstrap start from ----------------------------------------------------
SELECT week,
       MAX(CASE WHEN arrival_type = 'Booked'  THEN median_wait_min END) AS median_booked,
       MAX(CASE WHEN arrival_type = 'Walk-in' THEN median_wait_min END) AS median_walkin,
       MAX(CASE WHEN arrival_type = 'All'     THEN median_wait_min END) AS median_all,
       MAX(CASE WHEN arrival_type = 'Booked'  THEN n_seen END)          AS n_booked,
       MAX(CASE WHEN arrival_type = 'Walk-in' THEN n_seen END)          AS n_walkin
FROM v_weekly_medians
GROUP BY week
ORDER BY week;
