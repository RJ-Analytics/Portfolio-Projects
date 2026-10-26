-- ============================================================================
-- 05  Attendance, staffing and load  (MySQL 8.0+)
-- Waits rise when the clinic is busier. "Visits per doctor-day" is the exposure used in the R adjustment.
-- ============================================================================
USE clinic_waits;

CREATE OR REPLACE VIEW v_weekly_load AS
SELECT v.week, MIN(v.post) AS post, COUNT(*) AS visits, COUNT(DISTINCT v.visit_date) AS open_days,
       SUM(CASE WHEN v.arrival_type = 'Booked'  THEN 1 ELSE 0 END) AS visits_booked,
       SUM(CASE WHEN v.arrival_type = 'Walk-in' THEN 1 ELSE 0 END) AS visits_walkin
FROM visits v GROUP BY v.week;

CREATE OR REPLACE VIEW v_weekly_doctor_days AS
SELECT FLOOR((DATEDIFF(s.visit_date, '2025-02-03')) / 7) + 1 AS week, SUM(s.doctors) AS doctor_days
FROM daily_staffing s GROUP BY FLOOR((DATEDIFF(s.visit_date, '2025-02-03')) / 7) + 1;

-- A. Weekly load with a 4-week moving average and the change from the previous week (window functions) ---------------------------
SELECT l.week, l.post, l.visits, d.doctor_days, l.visits * 1.0 / d.doctor_days AS visits_per_doctor_day,
       AVG(l.visits) OVER (ORDER BY l.week ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS visits_4wk_avg,
       l.visits - LAG(l.visits) OVER (ORDER BY l.week)                              AS change_vs_prev_week,
       l.visits_walkin * 1.0 / l.visits                                                    AS walkin_share
FROM v_weekly_load l JOIN v_weekly_doctor_days d ON d.week = l.week
ORDER BY l.week;

-- B. Did attendance really fall? Average weekly visits by phase (before rule / after rule, before and after the dip) ---------------------
SELECT CASE WHEN week < 19 THEN '1 weeks 1-18' WHEN week < 24 THEN '2 weeks 19-23' WHEN week <= 33 THEN '3 weeks 24-33' ELSE '4 weeks 34-39' END AS phase,
       COUNT(*) AS weeks, AVG(visits) AS avg_weekly_visits, AVG(visits_booked) AS avg_booked, AVG(visits_walkin) AS avg_walkin
FROM v_weekly_load GROUP BY CASE WHEN week < 19 THEN '1 weeks 1-18' WHEN week < 24 THEN '2 weeks 19-23' WHEN week <= 33 THEN '3 weeks 24-33' ELSE '4 weeks 34-39' END
ORDER BY phase;
