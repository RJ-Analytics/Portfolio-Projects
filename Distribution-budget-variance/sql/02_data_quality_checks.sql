-- ============================================================================
-- 02  Data-quality checks  (MySQL 8.0+)   expected results in the comments
-- ============================================================================
USE distribution_finance;

-- Q1. Journals whose debits and credits differ (excluding those known to lose a line in the export). Expect 0.
SELECT COUNT(*) AS unbalanced_journals
FROM (SELECT journal_id
      FROM gl_lines
      WHERE flag_missing_contra = 0
      GROUP BY journal_id
      HAVING ABS(SUM(debit_ugx) - SUM(credit_ugx)) > 1) x;

-- Q2. Journals exported without their payables (contra) line. Expect 24.
SELECT COUNT(DISTINCT journal_id) AS journals_missing_contra FROM gl_lines WHERE flag_missing_contra = 1;

-- Q3. Duplicate (journal_id, line_no) keys. Expect 0.
SELECT COUNT(*) AS duplicate_keys
FROM (SELECT journal_id, line_no FROM gl_lines GROUP BY journal_id, line_no HAVING COUNT(*) > 1) d;

-- Q4. Anti-join: P&L ledger lines whose budget line does not exist in the budget structure. Expect 0.
SELECT COUNT(*) AS pnl_lines_without_budget_line
FROM gl_lines g
LEFT JOIN budget_lines b ON b.budget_line_id = g.budget_line_id
WHERE g.report_section IN ('Revenue', 'Cost of sales', 'Operating expense')
  AND b.budget_line_id IS NULL;

-- Q5. Anti-join: budgeted fiscal-year x depot x line combinations with no actual posting at all.
SELECT COUNT(*) AS budgeted_but_never_posted
FROM (SELECT DISTINCT fiscal_year, depot_id, budget_line_id FROM budget_monthly) b
LEFT JOIN (SELECT DISTINCT fiscal_year, depot_id, budget_line_id
           FROM gl_lines
           WHERE report_section IN ('Revenue', 'Cost of sales', 'Operating expense')) a
       ON a.fiscal_year = b.fiscal_year AND a.depot_id = b.depot_id AND a.budget_line_id = b.budget_line_id
WHERE a.budget_line_id IS NULL;

-- Q6. How many lines were repaired by rule, and how big are they? (retired account 36, suspense keyword 135, suspense default 15)
SELECT reclass_method, COUNT(*) AS lines, SUM(debit_ugx) AS debit_ugx
FROM gl_lines
WHERE reclass_method <> ''
GROUP BY reclass_method
ORDER BY reclass_method;

-- Q7. Lines whose depot had to be inferred or left unallocated.
SELECT depot_method, COUNT(*) AS lines
FROM gl_lines
WHERE depot_method <> 'given'
GROUP BY depot_method
ORDER BY depot_method;

-- Q8. Lines whose accounting period is later than the posting month (invoice dated in one month, booked in the next). Expect 220.
SELECT SUM(flag_period_shift) AS period_shifted_lines FROM gl_lines;

-- Q9. Operating-expense lines parked in sundry because suspense had no usable narration. Expect 15 lines.
SELECT COUNT(*) AS suspense_parked_in_sundry
FROM gl_lines
WHERE reclass_method = 'suspense_default';
