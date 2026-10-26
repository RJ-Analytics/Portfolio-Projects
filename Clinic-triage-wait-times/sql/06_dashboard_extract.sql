-- ============================================================================
-- 06  The weekly extract behind the dashboard  (MySQL 8.0+)
-- One row per week. Save the result as tableau/weekly_extract_sql.csv or point Tableau at this view directly.
-- (The bootstrap bands come from R; see r/01_weekly_bootstrap.R and tableau/weekly_dashboard_data.csv.)
-- ============================================================================
USE clinic_waits;

CREATE OR REPLACE VIEW v_weekly_dashboard AS
SELECT m.week, l.post,
       MAX(CASE WHEN m.arrival_type = 'Booked'  THEN m.median_wait_min END) AS median_booked,
       MAX(CASE WHEN m.arrival_type = 'Walk-in' THEN m.median_wait_min END) AS median_walkin,
       MAX(CASE WHEN m.arrival_type = 'All'     THEN m.median_wait_min END) AS median_all,
       l.visits, l.visits_booked, l.visits_walkin, d.doctor_days, l.visits * 1.0 / d.doctor_days AS visits_per_doctor_day
FROM v_weekly_medians m
JOIN v_weekly_load l ON l.week = m.week
JOIN v_weekly_doctor_days d ON d.week = m.week
GROUP BY m.week, l.post, l.visits, l.visits_booked, l.visits_walkin, d.doctor_days;

SELECT * FROM v_weekly_dashboard ORDER BY week;
