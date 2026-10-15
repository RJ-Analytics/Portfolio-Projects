-- ============================================================================
-- 04  Volume / price / timing split of operating-expense variances  (MySQL 8.0+)
--   volume : (actual qty - budget qty) x budget rate          (variable lines with a driver)
--   timing : monthly variance minus the line's full-year variance spread on budget phasing (lump-sum / phased lines)
--   price  : whatever is left (rate, price, one-offs)
-- Uses window functions: SUM() OVER (PARTITION BY ...) for the full-year totals behind the timing effect.
-- ============================================================================
USE distribution_finance;

CREATE OR REPLACE VIEW v_opex_variance AS
WITH base AS (
  SELECT p.fiscal_year, p.period, p.month_no, p.quarter_no, p.depot_id, p.budget_line_id, p.behaviour, p.timing_eligible,
         p.budget_ugx, p.actual_ugx, p.variance_ugx, d.budget_qty, d.actual_qty
  FROM v_pnl_monthly p
  LEFT JOIN drivers d ON d.period = p.period AND d.depot_id = p.depot_id
                     AND d.driver = CASE WHEN p.behaviour = 'Variable' THEN p.driver END
  WHERE p.section = 'Operating expense'
),
vol AS (
  SELECT base.*,
         CASE WHEN behaviour = 'Variable' AND budget_qty > 0 AND actual_qty > 0 AND budget_ugx > 0
              THEN (actual_qty - budget_qty) * budget_ugx / budget_qty ELSE 0 END AS volume_ugx
  FROM base
),
fy AS (
  SELECT vol.*,
         SUM(CASE WHEN timing_eligible = 'Y' THEN variance_ugx END) OVER (PARTITION BY fiscal_year, depot_id, budget_line_id) AS fy_var,
         SUM(CASE WHEN timing_eligible = 'Y' THEN budget_ugx   END) OVER (PARTITION BY fiscal_year, depot_id, budget_line_id) AS fy_bud
  FROM vol
),
tm AS (
  SELECT fy.*,
         CASE WHEN timing_eligible = 'Y' AND fy_bud > 0 THEN variance_ugx - fy_var * budget_ugx / fy_bud ELSE 0 END AS timing_ugx
  FROM fy
)
SELECT fiscal_year, period, month_no, quarter_no, depot_id, budget_line_id, behaviour, timing_eligible,
       budget_ugx, actual_ugx, variance_ugx, volume_ugx, timing_ugx,
       variance_ugx - volume_ugx - timing_ugx AS price_ugx
FROM tm;

-- A. Quarterly decomposition -----------------------------------------------------------------------------------
SELECT fiscal_year, quarter_no,
       SUM(budget_ugx) AS budget, SUM(actual_ugx) AS actual, SUM(variance_ugx) AS variance,
       SUM(volume_ugx) AS volume, SUM(price_ugx) AS price_rate, SUM(timing_ugx) AS timing
FROM v_opex_variance
GROUP BY fiscal_year, quarter_no
ORDER BY fiscal_year, quarter_no;

-- B. Full-year variance by line, ranked, with a running share (Pareto) for FY2025 ---------------------------------
WITH ln AS (
  SELECT v.budget_line_id, l.budget_line,
         SUM(v.budget_ugx) AS budget, SUM(v.variance_ugx) AS variance,
         SUM(v.volume_ugx) AS volume, SUM(v.price_ugx) AS price_rate, SUM(v.timing_ugx) AS timing
  FROM v_opex_variance v JOIN budget_lines l ON l.budget_line_id = v.budget_line_id
  WHERE v.fiscal_year = 2025
  GROUP BY v.budget_line_id, l.budget_line
)
SELECT ROW_NUMBER() OVER (ORDER BY ABS(variance) DESC)                           AS rnk,
       budget_line, budget, variance, variance / budget AS variance_pct, volume, price_rate, timing,
       SUM(ABS(variance)) OVER (ORDER BY ABS(variance) DESC) / SUM(ABS(variance)) OVER () AS cumulative_share
FROM ln
ORDER BY rnk;
