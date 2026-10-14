-- ============================================================================
-- 04  RFM scoring with NTILE  (MySQL 8.0+)   as of 31 Dec 2025, trailing 12 months
-- Ties are broken by member_id so the result is deterministic.
-- ============================================================================
USE retail_coop;

CREATE OR REPLACE VIEW v_rfm_2025 AS
WITH base AS (
  SELECT member_id_valid AS member_id,
         DATEDIFF('2025-12-31', MAX(txn_date))  AS recency_days,
         COUNT(*)                               AS frequency_12m,
         SUM(basket_value_ugx)                  AS monetary_12m
  FROM transactions
  WHERE member_id_valid IS NOT NULL
    AND DATEDIFF('2025-12-31', txn_date) BETWEEN 0 AND 364     -- last 365 days
  GROUP BY member_id_valid
), scored AS (
  SELECT b.*,
         NTILE(5) OVER (ORDER BY recency_days DESC, member_id) AS r_score,   -- 5 = most recent
         NTILE(5) OVER (ORDER BY frequency_12m,    member_id)  AS f_score,
         NTILE(5) OVER (ORDER BY monetary_12m,     member_id)  AS m_score
  FROM base b
)
SELECT *, CONCAT(r_score, f_score, m_score) AS rfm_code,
       CASE WHEN r_score >= 4 AND f_score >= 4                    THEN 'Champions'
            WHEN r_score <= 2 AND f_score >= 4 AND m_score >= 4   THEN 'Cant lose them'
            WHEN r_score <= 2 AND f_score >= 3                    THEN 'At risk'
            WHEN r_score >= 3 AND f_score >= 3                    THEN 'Loyal'
            WHEN r_score >= 3                                     THEN 'Promising / New'
            WHEN r_score = 2                                      THEN 'About to sleep'
            ELSE 'Hibernating' END AS segment
FROM scored;

-- Segment summary
SELECT segment,
       COUNT(*)                                          AS members,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS pct_members,
       SUM(monetary_12m)                                 AS spend_12m,
       ROUND(100.0 * SUM(monetary_12m) / SUM(SUM(monetary_12m)) OVER (), 1) AS pct_spend
FROM v_rfm_2025
GROUP BY segment
ORDER BY spend_12m DESC;
