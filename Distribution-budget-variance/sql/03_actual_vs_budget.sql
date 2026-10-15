-- ============================================================================
-- 03  Actual vs budget  (MySQL 8.0+)
--   v_actual_spread : actuals by month x depot x line, with no-depot (UNA) lines spread pro rata
--   v_pnl_monthly   : actual and budget side by side (FULL JOIN emulated with a key union)
-- ============================================================================
USE distribution_finance;

CREATE OR REPLACE VIEW v_actual_spread AS
WITH known AS (
  SELECT period, depot_id, budget_line_id, SUM(pnl_amount_ugx) AS amt
  FROM gl_lines
  WHERE report_section IN ('Revenue', 'Cost of sales', 'Operating expense') AND depot_id <> 'UNA'
  GROUP BY period, depot_id, budget_line_id
),
unalloc AS (
  SELECT period, budget_line_id, SUM(pnl_amount_ugx) AS amt
  FROM gl_lines
  WHERE report_section IN ('Revenue', 'Cost of sales', 'Operating expense') AND depot_id = 'UNA'
  GROUP BY period, budget_line_id
),
weighted AS (
  SELECT k.*,
         CASE WHEN k.amt > 0 THEN k.amt ELSE 0 END AS wt,
         SUM(CASE WHEN k.amt > 0 THEN k.amt ELSE 0 END) OVER (PARTITION BY k.period, k.budget_line_id) AS wt_total
  FROM known k
)
SELECT w.period, w.depot_id, w.budget_line_id,
       w.amt + COALESCE(u.amt * w.wt / NULLIF(w.wt_total, 0), 0) AS actual_ugx
FROM weighted w
LEFT JOIN unalloc u ON u.period = w.period AND u.budget_line_id = w.budget_line_id;
-- (In this data every unallocated line-month has identified postings to spread over, so no fallback rule is needed.)

CREATE OR REPLACE VIEW v_pnl_monthly AS
SELECT CAST(SUBSTR(k.period, 1, 4) AS UNSIGNED)                       AS fiscal_year,
       k.period,
       CAST(SUBSTR(k.period, 6, 2) AS UNSIGNED)                       AS month_no,
       FLOOR((CAST(SUBSTR(k.period, 6, 2) AS UNSIGNED) - 1) / 3) + 1  AS quarter_no,
       k.depot_id, k.budget_line_id,
       l.section, l.cost_group, l.behaviour, l.timing_eligible, l.driver,
       COALESCE(b.budget_ugx, 0)                                      AS budget_ugx,
       COALESCE(a.actual_ugx, 0)                                      AS actual_ugx,
       COALESCE(a.actual_ugx, 0) - COALESCE(b.budget_ugx, 0)          AS variance_ugx
FROM (SELECT period, depot_id, budget_line_id FROM v_actual_spread
      UNION
      SELECT period, depot_id, budget_line_id FROM budget_monthly) k
LEFT JOIN v_actual_spread a ON a.period = k.period AND a.depot_id = k.depot_id AND a.budget_line_id = k.budget_line_id
LEFT JOIN budget_monthly  b ON b.period = k.period AND b.depot_id = k.depot_id AND b.budget_line_id = k.budget_line_id
JOIN budget_lines l ON l.budget_line_id = k.budget_line_id;

-- A. Quarterly P&L with margins (actual) -------------------------------------------------------------------
SELECT fiscal_year, quarter_no,
       SUM(CASE WHEN section = 'Revenue'           THEN actual_ugx END)                        AS revenue_ugx,
       SUM(CASE WHEN section = 'Cost of sales'     THEN actual_ugx END)                        AS cogs_ugx,
       SUM(CASE WHEN section = 'Operating expense' THEN actual_ugx END)                        AS opex_ugx,
       SUM(CASE WHEN section = 'Revenue' THEN actual_ugx
                WHEN section IN ('Cost of sales', 'Operating expense') THEN -actual_ugx END)   AS operating_profit_ugx,
       SUM(CASE WHEN section = 'Revenue' THEN actual_ugx
                WHEN section IN ('Cost of sales', 'Operating expense') THEN -actual_ugx END)
         / SUM(CASE WHEN section = 'Revenue' THEN actual_ugx END)                              AS operating_margin
FROM v_pnl_monthly
GROUP BY fiscal_year, quarter_no
ORDER BY fiscal_year, quarter_no;

-- B. Full-year opex: budget, actual and variance ------------------------------------------------------------
SELECT fiscal_year, SUM(budget_ugx) AS opex_budget, SUM(actual_ugx) AS opex_actual,
       SUM(variance_ugx) AS opex_variance, SUM(variance_ugx) / SUM(budget_ugx) AS opex_variance_pct
FROM v_pnl_monthly
WHERE section = 'Operating expense'
GROUP BY fiscal_year
ORDER BY fiscal_year;
