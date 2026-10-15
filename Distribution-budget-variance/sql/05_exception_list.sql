-- ============================================================================
-- 05  Monthly exception list  (MySQL 8.0+)
--  A budget line is an exception in a month when |variance| >= min_abs AND >= min_pct of budget.
--  LAG / LEAD mark flags that are cancelled by the opposite movement in the neighbouring month (posting-lag noise).
--  Thresholds live in the params CTE so the file is portable; edit them there.
-- ============================================================================
USE distribution_finance;

WITH params AS (SELECT 2025 AS fy, 1000000 AS min_abs, 0.10 AS min_pct),
months AS (SELECT DISTINCT period FROM budget_monthly),
grid AS (
  SELECT l.budget_line_id, l.budget_line, m.period
  FROM budget_lines l CROSS JOIN months m
  WHERE l.section = 'Operating expense'
),
lm AS (
  SELECT g.budget_line_id, g.budget_line, g.period,
         COALESCE(SUM(v.budget_ugx), 0)   AS budget_ugx,
         COALESCE(SUM(v.variance_ugx), 0) AS variance_ugx
  FROM grid g
  LEFT JOIN v_pnl_monthly v ON v.budget_line_id = g.budget_line_id AND v.period = g.period
  GROUP BY g.budget_line_id, g.budget_line, g.period
),
flagged AS (
  SELECT lm.*,
         LAG(variance_ugx)  OVER (PARTITION BY budget_line_id ORDER BY period) AS prev_var,
         LEAD(variance_ugx) OVER (PARTITION BY budget_line_id ORDER BY period) AS next_var,
         CASE WHEN ABS(variance_ugx) >= p.min_abs
               AND (budget_ugx = 0 OR ABS(variance_ugx) / budget_ugx >= p.min_pct) THEN 1 ELSE 0 END AS is_exception
  FROM lm CROSS JOIN params p
)
SELECT period, budget_line, budget_ugx, variance_ugx, variance_ugx / NULLIF(budget_ugx, 0) AS variance_pct,
       CASE WHEN (prev_var * variance_ugx < 0 AND ABS(prev_var) >= 0.7 * ABS(variance_ugx))
              OR (next_var * variance_ugx < 0 AND ABS(next_var) >= 0.7 * ABS(variance_ugx)) THEN 1 ELSE 0 END AS offset_by_adjacent_month
FROM flagged
WHERE is_exception = 1 AND period LIKE '2025-%'
ORDER BY period, ABS(variance_ugx) DESC;

-- Summary: how short is the list compared with reviewing every line every month?
WITH params AS (SELECT 1000000 AS min_abs, 0.10 AS min_pct),
months AS (SELECT DISTINCT period FROM budget_monthly WHERE period LIKE '2025-%'),
lm AS (
  SELECT l.budget_line_id, m.period,
         COALESCE(SUM(v.budget_ugx), 0) AS budget_ugx, COALESCE(SUM(v.variance_ugx), 0) AS variance_ugx,
         COALESCE(SUM(v.actual_ugx), 0) AS actual_ugx
  FROM budget_lines l CROSS JOIN months m
  LEFT JOIN v_pnl_monthly v ON v.budget_line_id = l.budget_line_id AND v.period = m.period
  WHERE l.section = 'Operating expense'
  GROUP BY l.budget_line_id, m.period
)
SELECT COUNT(*)                                                                    AS line_months_in_full_review,
       SUM(CASE WHEN ABS(variance_ugx) >= min_abs AND (budget_ugx = 0 OR ABS(variance_ugx) / budget_ugx >= min_pct) THEN 1 ELSE 0 END) AS exceptions,
       SUM(CASE WHEN ABS(variance_ugx) >= min_abs AND (budget_ugx = 0 OR ABS(variance_ugx) / budget_ugx >= min_pct) THEN ABS(variance_ugx) ELSE 0 END)
         / SUM(ABS(variance_ugx))                                                  AS share_of_gross_abs_variance
FROM lm CROSS JOIN params
WHERE budget_ugx > 0 OR actual_ugx <> 0;
