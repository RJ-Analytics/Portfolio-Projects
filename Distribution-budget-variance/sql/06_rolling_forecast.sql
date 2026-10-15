-- ============================================================================
-- 06  Rolling full-year opex forecast at a cut-off month  (MySQL 8.0+)
--  Timing lines  : forecast = MAX(full-year budget, YTD actual)
--  Other lines   : YTD actual + remaining budget x (actual / budget over the last 3 months)
--  Static        : YTD actual + remaining budget  (what you get by just carrying the budget forward)
--  Change the cut-off in params (3 to 11).
-- ============================================================================
USE distribution_finance;

WITH params AS (SELECT 2025 AS fy, 9 AS cut),
lm AS (
  SELECT v.budget_line_id, v.timing_eligible, v.month_no, SUM(v.budget_ugx) AS b, SUM(v.actual_ugx) AS a
  FROM v_pnl_monthly v CROSS JOIN params p
  WHERE v.section = 'Operating expense' AND v.fiscal_year = p.fy
  GROUP BY v.budget_line_id, v.timing_eligible, v.month_no
),
agg AS (
  SELECT lm.budget_line_id, lm.timing_eligible,
         SUM(b) AS fy_b, SUM(a) AS fy_a,
         SUM(CASE WHEN month_no <= p.cut THEN b ELSE 0 END) AS ytd_b,
         SUM(CASE WHEN month_no <= p.cut THEN a ELSE 0 END) AS ytd_a,
         SUM(CASE WHEN month_no <= p.cut AND month_no > p.cut - 3 THEN b ELSE 0 END) AS l3_b,
         SUM(CASE WHEN month_no <= p.cut AND month_no > p.cut - 3 THEN a ELSE 0 END) AS l3_a
  FROM lm CROSS JOIN params p
  GROUP BY lm.budget_line_id, lm.timing_eligible
),
fc AS (
  SELECT agg.*,
         ytd_a + (fy_b - ytd_b)                                                                  AS fy_static,
         CASE WHEN timing_eligible = 'Y' THEN GREATEST(fy_b, ytd_a)
              ELSE ytd_a + (fy_b - ytd_b) * CASE WHEN l3_b > 0 THEN l3_a / l3_b ELSE 1 END END   AS fy_rolling
  FROM agg
)
SELECT l.budget_line, fc.fy_b AS fy_budget, fc.ytd_a, fc.fy_static, fc.fy_rolling, fc.fy_a AS fy_actual,
       fc.fy_static / fc.fy_a - 1 AS static_error_pct, fc.fy_rolling / fc.fy_a - 1 AS rolling_error_pct
FROM fc JOIN budget_lines l ON l.budget_line_id = fc.budget_line_id
ORDER BY ABS(fc.fy_rolling - fc.fy_a) DESC;

-- Total opex ----------------------------------------------------------------------------------------------------
WITH params AS (SELECT 2025 AS fy, 9 AS cut),
lm AS (
  SELECT v.budget_line_id, v.timing_eligible, v.month_no, SUM(v.budget_ugx) AS b, SUM(v.actual_ugx) AS a
  FROM v_pnl_monthly v CROSS JOIN params p
  WHERE v.section = 'Operating expense' AND v.fiscal_year = p.fy
  GROUP BY v.budget_line_id, v.timing_eligible, v.month_no
),
agg AS (
  SELECT lm.budget_line_id, lm.timing_eligible, SUM(b) AS fy_b, SUM(a) AS fy_a,
         SUM(CASE WHEN month_no <= p.cut THEN b ELSE 0 END) AS ytd_b, SUM(CASE WHEN month_no <= p.cut THEN a ELSE 0 END) AS ytd_a,
         SUM(CASE WHEN month_no <= p.cut AND month_no > p.cut - 3 THEN b ELSE 0 END) AS l3_b,
         SUM(CASE WHEN month_no <= p.cut AND month_no > p.cut - 3 THEN a ELSE 0 END) AS l3_a
  FROM lm CROSS JOIN params p GROUP BY lm.budget_line_id, lm.timing_eligible
)
SELECT SUM(ytd_a + (fy_b - ytd_b)) AS fy_static_total,
       SUM(CASE WHEN timing_eligible = 'Y' THEN GREATEST(fy_b, ytd_a)
                ELSE ytd_a + (fy_b - ytd_b) * CASE WHEN l3_b > 0 THEN l3_a / l3_b ELSE 1 END END) AS fy_rolling_total,
       SUM(fy_a) AS fy_actual_total
FROM agg;
