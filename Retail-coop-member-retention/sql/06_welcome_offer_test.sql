-- ============================================================================
-- 06  Did moving the welcome voucher from month 6 to week 2 (3 Mar 2025) help?  (MySQL 8.0+)
-- Metric: share of new members with NO purchase between day 91 and day 180 after joining.
-- Only members with the full 180 days observed (joined on/before 4 Jul 2025).
-- ============================================================================
USE retail_coop;

WITH eligible AS (
  SELECT member_id, join_date,
         CASE WHEN join_date >= '2025-03-03' THEN 'post (week-2 SMS offer)'
              WHEN join_date >= '2024-03-03' AND join_date < '2024-07-05' THEN 'pre: same months of 2024'
         END AS grp
  FROM members
  WHERE join_date >= '2024-03-03' AND DATEDIFF('2025-12-31', join_date) >= 180
), flagged AS (
  SELECT e.*,
         CASE WHEN EXISTS (SELECT 1 FROM transactions t
                           WHERE t.member_id_valid = e.member_id
                             AND DATEDIFF(t.txn_date, e.join_date) BETWEEN 91 AND 180)
              THEN 0 ELSE 1 END AS went_quiet
  FROM eligible e
)
SELECT grp, COUNT(*) AS members, SUM(went_quiet) AS went_quiet,
       ROUND(100.0 * AVG(went_quiet), 1) AS pct_quiet_91_180
FROM flagged
WHERE grp IS NOT NULL
GROUP BY grp;
-- The significance test (two-proportion z) is in src/03_cohorts_and_tenure.py.
