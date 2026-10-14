-- ============================================================================
-- 05  Cohort retention by join month  (MySQL 8.0+)
-- Cohorts = members who joined 2023-01 .. 2025-11 (full history inside the till window)
-- retention(k) = share of the cohort with at least one purchase k months after the join month
-- ============================================================================
USE retail_coop;

WITH cohort AS (
  SELECT member_id, join_date,
         DATE_FORMAT(join_date, '%Y-%m')                 AS cohort_month,
         YEAR(join_date) * 12 + MONTH(join_date)         AS join_idx
  FROM members
  WHERE join_date BETWEEN '2023-01-01' AND '2025-12-31'
), cohort_size AS (
  SELECT cohort_month, COUNT(*) AS cohort_size FROM cohort GROUP BY cohort_month
), activity AS (
  SELECT c.cohort_month,
         (YEAR(t.txn_date) * 12 + MONTH(t.txn_date)) - c.join_idx AS k,
         COUNT(DISTINCT t.member_id_valid)                         AS active_members
  FROM cohort c
  JOIN transactions t ON t.member_id_valid = c.member_id AND t.txn_date >= c.join_date
  GROUP BY c.cohort_month, k
)
SELECT a.cohort_month, a.k, cs.cohort_size, a.active_members,
       ROUND(a.active_members * 1.0 / cs.cohort_size, 4) AS retention
FROM activity a JOIN cohort_size cs USING (cohort_month)
WHERE a.k BETWEEN 0 AND 12
ORDER BY a.cohort_month, a.k;

-- Average retention curve across all cohorts that have fully observed month k
WITH cohort AS (
  SELECT member_id, join_date, DATE_FORMAT(join_date, '%Y-%m') AS cohort_month,
         YEAR(join_date) * 12 + MONTH(join_date) AS join_idx
  FROM members WHERE join_date BETWEEN '2023-01-01' AND '2025-12-31'
), act AS (
  SELECT c.cohort_month, c.join_idx,
         (YEAR(t.txn_date) * 12 + MONTH(t.txn_date)) - c.join_idx AS k,
         COUNT(DISTINCT t.member_id_valid) AS active_members
  FROM cohort c JOIN transactions t ON t.member_id_valid = c.member_id AND t.txn_date >= c.join_date
  GROUP BY c.cohort_month, c.join_idx, k
), size AS (SELECT cohort_month, COUNT(*) AS n FROM cohort GROUP BY cohort_month)
SELECT a.k, ROUND(SUM(a.active_members) * 1.0 / SUM(s.n), 4) AS avg_retention
FROM act a JOIN size s USING (cohort_month)
WHERE a.k BETWEEN 0 AND 12
  AND a.join_idx + a.k <= (2025 * 12 + 11)             -- month k must be a complete month (<= Nov 2025)
GROUP BY a.k ORDER BY a.k;
