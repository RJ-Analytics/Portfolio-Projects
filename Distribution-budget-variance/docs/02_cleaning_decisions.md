# Cleaning decisions

Cleaning is a series of judgement calls. Each row says what was found, what was decided, what the alternative was, and how much money it touches,
so a reviewer can disagree with a decision and see what it would change. Figures come from `reports/cleaning_log_*.csv`.

| # | Finding | Decision | Alternative considered | Effect |
|---|---|---|---|---|
| 1 | Two ledger schemas | Align to the ERP names; keep `source_file` | Keep separate tables | 39,384 rows in one table |
| 2 | Mixed date formats (ISO, `dd/mm/yyyy`, `dd-Mon-yyyy`) | Parse each by pattern; fail if any date is unparsed. Never let the parser guess day/month order | `pd.to_datetime` on everything (silently swaps day and month for some dates) | 0 unparsed |
| 3 | Duplicate lines | Drop on `(journal_id, line_no)` after asserting the duplicates carry identical date, account and amount | Drop on all columns (misses the 150 that differ in text case) | 506 lines, UGX 371.6m of double-counted debits and credits |
| 4 | Expense keyed 10x too high | Divide by 10 **only** when the journal balances after doing so | Delete the journal; leave it | 14 lines; UGX 60.2m of overstated expense removed |
| 5 | Journal missing its payables line | Keep the expense line, flag the journal | Fabricate the missing line | 24 journals, UGX 7.2m. No P&L effect; trial balance excludes them |
| 6 | Retired account 6330 | Map to Travel & subsistence (its predecessor) by an explicit rule in `config.py` | Drop; park in sundry | 36 lines, UGX 2.3m |
| 7 | Suspense account 6999 | Reclassify by narration keyword; if none, park in sundry and flag | Leave in suspense (understates real lines); allocate pro rata | 135 reclassified, 15 parked (UGX 3.6m) |
| 8 | Accounting period later than posting date | Use the **period**, not the date: management accounts follow the period. Flag the lines | Use posting date | 220 lines, UGX 25.2m moved a month later. Creates small offsetting swings in lines like rent (see below) |
| 9 | Sales catch-up after outage lands next month | Move to the month named in the narration | Leave; adjust the sales-system side | 36 lines, UGX 8.5m revenue; reconciliation falls from 6 breaches to 0 |
| 10 | Blank depot | Infer from journal, then narration city, else `UNA`; in step 4 spread `UNA` pro rata by line and month | Assume Kampala (pushes cost to the biggest depot); drop | 555 inferred; 243 lines / UGX 20.9m of opex spread |
| 11 | Sales-system depot-month missing | Rebuild from ledger revenue / neighbouring-month price per case; flag `imputed` | Leave a hole (breaks the volume variance that month) | 5 rows |
| 12 | Fleet-log km blank | Litres x that depot's km-per-litre for the year; flag | Drop the month | 1 row |
| 13 | Budget subtotal rows inside the data | Set aside as control totals and verify | Delete silently | 70 control rows verified |

## Consequences you should know about
* **Depot-level numbers are slightly noisy.** The unallocated spread is an estimate. One FY2024 combination (Gulu fleet insurance) was budgeted but its
  only journal had no depot and no city, so it was spread to other depots; SQL check Q5 reports exactly this one combination. Company totals are unaffected.
* **Period shifts create offsetting pairs.** A rent invoice dated 31 August but booked into September shows as an underspend in August and an
  overspend in September. The exception list marks flags that are cancelled by the neighbouring month (`offset_by_adjacent_month`) so a reviewer
  can ignore them.
* **Nothing was "fixed" silently.** Every repaired line carries a flag column (`flag_tenx_fixed`, `reclass_method`, `depot_method`, ...) in
  `gl_clean.csv`, so any number can be traced back.
