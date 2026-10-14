-- ============================================================================
-- 03  Purchase gaps with LAG() and a per-member median gap  (MySQL 8.0+)
-- Why: a flat "no purchase in 90 days" rule mislabels members who naturally shop every 2-3 months.
-- ============================================================================
USE retail_coop;

-- Q1. Distribution of days between consecutive purchases (all members)
WITH gaps AS (
  SELECT member_id_valid AS member_id, txn_date,
         DATEDIFF(txn_date, LAG(txn_date) OVER (PARTITION BY member_id_valid ORDER BY txn_date, transaction_id)) AS gap_days
  FROM transactions WHERE member_id_valid IS NOT NULL
)
SELECT CASE WHEN gap_days <= 7   THEN '0-7'
            WHEN gap_days <= 14  THEN '8-14'
            WHEN gap_days <= 30  THEN '15-30'
            WHEN gap_days <= 60  THEN '31-60'
            WHEN gap_days <= 90  THEN '61-90'
            WHEN gap_days <= 180 THEN '91-180'
            ELSE '181+' END AS gap_bucket,
       COUNT(*) AS purchases,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM gaps WHERE gap_days IS NOT NULL
GROUP BY gap_bucket
ORDER BY MIN(gap_days);

-- Q2. Median gap per member (MySQL has no MEDIAN(), so use ROW_NUMBER) and members "silent"
--     for more than 2x their own median gap at 31 Dec 2025
WITH gaps AS (
  SELECT member_id_valid AS member_id, txn_date,
         DATEDIFF(txn_date, LAG(txn_date) OVER (PARTITION BY member_id_valid ORDER BY txn_date, transaction_id)) AS gap_days
  FROM transactions WHERE member_id_valid IS NOT NULL
), ranked AS (
  SELECT member_id, gap_days,
         ROW_NUMBER() OVER (PARTITION BY member_id ORDER BY gap_days) AS rn,
         COUNT(*)     OVER (PARTITION BY member_id)                   AS cnt
  FROM gaps WHERE gap_days IS NOT NULL
), med AS (
  SELECT member_id, AVG(gap_days) AS median_gap
  FROM ranked
  WHERE rn IN (FLOOR((cnt + 1) / 2.0), CEIL((cnt + 1) / 2.0))
  GROUP BY member_id
), last_buy AS (
  SELECT member_id_valid AS member_id, MAX(txn_date) AS last_purchase
  FROM transactions WHERE member_id_valid IS NOT NULL GROUP BY member_id_valid
)
SELECT COUNT(*) AS members_with_gap_history,
       SUM(CASE WHEN DATEDIFF('2025-12-31', lb.last_purchase) > 2 * GREATEST(md.median_gap, 30) THEN 1 ELSE 0 END)
         AS silent_over_2x_own_gap,
       SUM(CASE WHEN DATEDIFF('2025-12-31', lb.last_purchase) > 90 THEN 1 ELSE 0 END) AS silent_over_90d_flat
FROM med md JOIN last_buy lb ON lb.member_id = md.member_id;
