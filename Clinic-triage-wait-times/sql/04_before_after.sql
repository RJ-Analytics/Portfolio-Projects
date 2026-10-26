-- ============================================================================
-- 04  Before / after the triage rule, and what the clinic's own report shows  (MySQL 8.0+)
-- ============================================================================
USE clinic_waits;

-- A. Median wait for the whole period before and after, by arrival type ---------------------------------------------------
WITH seen AS (SELECT post, arrival_type, wait_min FROM visits WHERE wait_min IS NOT NULL),
ranked AS (
  SELECT post, arrival_type, wait_min,
         ROW_NUMBER() OVER (PARTITION BY post, arrival_type ORDER BY wait_min) AS rn,
         COUNT(*)     OVER (PARTITION BY post, arrival_type)                   AS cnt
  FROM seen
)
SELECT post, arrival_type, AVG(wait_min) AS median_wait_min, MAX(cnt) AS n_seen
FROM ranked WHERE rn IN (FLOOR((cnt + 1) / 2), FLOOR(cnt / 2) + 1)
GROUP BY post, arrival_type ORDER BY arrival_type, post;

-- B. Who left without being seen? (the worst waits never show up in a median of seen patients) -------------------------------
SELECT post, arrival_type, COUNT(*) AS visits, SUM(left_before_seen) AS left_unseen,
       SUM(left_before_seen) * 1.0 / COUNT(*) AS left_unseen_rate,
       AVG(CASE WHEN left_before_seen = 1 THEN time_to_leave_min END) AS avg_minutes_before_leaving
FROM visits GROUP BY post, arrival_type ORDER BY arrival_type, post;

-- C. Replicate the clinic's monthly report: ONE pooled average wait for everyone (the last month, November, has a single day and is not in their report) -----------------------------------------------------
SELECT SUBSTR(CAST(visit_date AS CHAR), 1, 7) AS month, COUNT(wait_min) AS visits_seen, ROUND(AVG(wait_min), 1) AS pooled_average_wait,
       ROUND(SUM(CASE WHEN arrival_type = 'Walk-in' THEN 1 ELSE 0 END) * 1.0 / COUNT(*), 3) AS walkin_share
FROM visits WHERE wait_min IS NOT NULL
GROUP BY SUBSTR(CAST(visit_date AS CHAR), 1, 7) ORDER BY month;

-- D. Share of booked visits tagged Fast-track since the rule began -------------------------------------------------------------------------
SELECT SUM(CASE WHEN triage_cat = 'Fast-track' THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS fast_track_share_of_booked
FROM visits WHERE post = 1 AND arrival_type = 'Booked';
