-- ============================================================================
-- 02  Data-quality checks with anti-joins  (MySQL 8.0+)
-- ============================================================================
USE retail_coop;

-- Q1. Orphan keys: sales whose member_id does not exist in members
SELECT COUNT(*) AS orphan_sales
FROM transactions t
LEFT JOIN members m ON m.member_id = t.member_id
WHERE t.member_id IS NOT NULL AND m.member_id IS NULL;

-- Q2. Anonymous till sales (no member id captured)
SELECT COUNT(*) AS anonymous_sales FROM transactions WHERE member_id IS NULL;

-- Q3. Members with no purchases at all in 2023-2025
SELECT COUNT(*) AS members_never_purchased
FROM members m
WHERE NOT EXISTS (SELECT 1 FROM transactions t WHERE t.member_id_valid = m.member_id);

-- Q4. Stale CRM flag: members marked 'Active' who have not bought in 90+ days at 31 Dec 2025
WITH last_buy AS (
  SELECT member_id_valid AS member_id, MAX(txn_date) AS last_purchase
  FROM transactions WHERE member_id_valid IS NOT NULL GROUP BY member_id_valid
)
SELECT m.crm_status_raw,
       COUNT(*) AS members,
       SUM(CASE WHEN lb.last_purchase IS NULL THEN 1 ELSE 0 END)                                AS never_purchased,
       SUM(CASE WHEN DATEDIFF('2025-12-31', lb.last_purchase) <= 90 THEN 1 ELSE 0 END)           AS bought_last_90d,
       SUM(CASE WHEN DATEDIFF('2025-12-31', lb.last_purchase) > 90  THEN 1 ELSE 0 END)           AS quiet_over_90d
FROM members m LEFT JOIN last_buy lb ON lb.member_id = m.member_id
GROUP BY m.crm_status_raw;

-- Q5. Baskets that do not reconcile to their item lines (gross lines = net + discount)
SELECT COUNT(*) AS baskets_not_reconciling
FROM transactions t
JOIN (SELECT transaction_id, SUM(line_amount_ugx) AS lines_gross FROM transaction_items GROUP BY transaction_id) i
  ON i.transaction_id = t.transaction_id
WHERE ABS(i.lines_gross - (t.basket_value_ugx + t.discount_ugx)) > 1;

-- Q6. Members who joined AFTER their first recorded purchase (should be 0 after repair)
SELECT COUNT(*) AS join_after_first_purchase
FROM members m
JOIN (SELECT member_id_valid AS member_id, MIN(txn_date) AS first_purchase
      FROM transactions WHERE member_id_valid IS NOT NULL GROUP BY member_id_valid) f
  ON f.member_id = m.member_id
WHERE m.join_date > f.first_purchase;
