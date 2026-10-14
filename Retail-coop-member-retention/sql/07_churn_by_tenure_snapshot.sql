-- ============================================================================
-- 07  Snapshot churn table by tenure band  (MySQL 8.0+)
-- Snapshot 30 Sep 2025. Population = members who bought in the prior 180 days.
-- Outcome  = no purchase in the next 92 days (1 Oct - 31 Dec 2025).
-- ============================================================================
USE retail_coop;

WITH active AS (
  SELECT member_id_valid AS member_id
  FROM transactions
  WHERE member_id_valid IS NOT NULL AND txn_date <= '2025-09-30'
  GROUP BY member_id_valid
  HAVING DATEDIFF('2025-09-30', MAX(txn_date)) <= 180
), labelled AS (
  SELECT a.member_id, m.membership_tier, m.join_channel,
         DATEDIFF('2025-09-30', m.join_date) / 30.44 AS tenure_months,
         CASE WHEN EXISTS (SELECT 1 FROM transactions t
                           WHERE t.member_id_valid = a.member_id
                             AND t.txn_date > '2025-09-30' AND t.txn_date <= '2025-12-31')
              THEN 0 ELSE 1 END AS churned
  FROM active a JOIN members m ON m.member_id = a.member_id
)
SELECT CASE WHEN tenure_months <= 3  THEN '1: 0-3 m'
            WHEN tenure_months <= 6  THEN '2: 4-6 m'
            WHEN tenure_months <= 12 THEN '3: 7-12 m'
            WHEN tenure_months <= 24 THEN '4: 13-24 m'
            WHEN tenure_months <= 48 THEN '5: 25-48 m'
            ELSE '6: 49+ m' END AS tenure_band,
       COUNT(*)                          AS active_members,
       SUM(churned)                      AS churners,
       ROUND(100.0 * AVG(churned), 1)      AS churn_pct,
       ROUND(100.0 * SUM(churned) / SUM(SUM(churned)) OVER (), 1) AS pct_of_all_churners
FROM labelled
GROUP BY tenure_band
ORDER BY tenure_band;
