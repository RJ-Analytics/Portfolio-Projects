-- ============================================================================
-- 02  Data-quality checks  (MySQL 8.0+)   expected results in the comments
-- ============================================================================
USE clinic_waits;

-- Q1. Every study week has visits on 5-6 open days and none is empty. Expect 39 weeks.
SELECT COUNT(*) AS weeks_with_visits FROM (SELECT week FROM visits GROUP BY week HAVING COUNT(DISTINCT visit_date) BETWEEN 5 AND 6) w;

-- Q2. A wait exists exactly when the patient was seen. Expect 0.
SELECT COUNT(*) AS wait_state_mismatch FROM visits WHERE (wait_min IS NULL) <> (left_before_seen = 1);

-- Q3. No impossible waits (negative, or over 8 hours). Expect 0.
SELECT COUNT(*) AS implausible_waits FROM visits WHERE wait_min < 0 OR wait_min > 480;

-- Q4. Visits per study week and arrival type: smallest cell. Weekly medians rest on these counts.
SELECT MIN(n) AS smallest_week_type_cell FROM (SELECT week, arrival_type, COUNT(wait_min) AS n FROM visits GROUP BY week, arrival_type) c;

-- Q5. The triage-category field is only filled in after the new rule started. Expect 0 pre-change rows with a category other than Urgent/Not recorded.
SELECT COUNT(*) AS category_before_rule FROM visits WHERE post = 0 AND triage_cat NOT IN ('Urgent', 'Not recorded');

-- Q6. Anti-join: days in the visits table with no staffing row. Expect 0 (missing roster days were filled upstream and flagged).
SELECT COUNT(*) AS days_without_staffing
FROM (SELECT DISTINCT visit_date FROM visits) d LEFT JOIN daily_staffing s ON s.visit_date = d.visit_date WHERE s.visit_date IS NULL;

-- Q7. Rows whose arrival type was inferred, and how many roster days were filled.
SELECT (SELECT SUM(type_inferred) FROM visits) AS type_inferred_rows, (SELECT SUM(doctors_filled) FROM daily_staffing) AS roster_days_filled;

-- Q8. Daily visits agree between the two tables. Expect 0 days that differ.
SELECT COUNT(*) AS days_with_count_mismatch
FROM (SELECT visit_date, COUNT(*) AS n FROM visits GROUP BY visit_date) v JOIN daily_staffing s ON s.visit_date = v.visit_date WHERE s.visits <> v.n;
