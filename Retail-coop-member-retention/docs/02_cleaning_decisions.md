# Cleaning decisions and counts

All figures come from `reports/cleaning_log_members.csv` and `reports/cleaning_log_transactions.csv`, produced by the scripts.
Raw files are never modified.

## Members (`src/01_clean_members.py`)

| Problem | Count | Decision | Why |
|---|---:|---|---|
| Duplicate `member_id` rows | 85 | Keep first, drop the rest | Copies differ only in name case/spacing or phone prefix |
| Names with casing / spacing / "Surname, First" | 4,235 | Trim, collapse spaces, flip, Title Case | Needed for any display or fuzzy matching |
| Non-standard gender labels | 4,365 rows relabelled | Map to F / M / Unknown | Blank and "Unknown" kept as Unknown, not guessed |
| DOB blank | 490 | Leave missing | Do not impute age |
| DOB = 1900-01-01 or in the future | 136 | Set to missing | Placeholder / impossible |
| Join date blank | 25 | Fill from first purchase date | Needed for tenure |
| Join date later than first purchase | 25 (49 repaired in total with blanks) | Set to first purchase date | A member cannot buy before joining |
| Phone blank / too short | 494 | Set to missing, keep `has_valid_phone` | Normalised others to `+256XXXXXXXXX` |
| Email blank / malformed | 6,145 | Set to missing, keep `has_valid_email` | |
| District typos / casing / blank | 503 repaired, 186 blank | Fix typos; fill blanks from home-store district, flag with `district_imputed` | |
| Join channel variants / blank | 749 | Map to 5 channels, blanks -> Unknown | |
| Household size 0, 25, 99 | 62 | Set to missing | Impossible values |
| Marketing opt-in (8 codes) | all | Map to True / False; blank stays missing | Do not assume consent |
| CRM status | all | Kept as `crm_status_raw`, **not used as a label** | Maintained by hand and stale (see README) |

Date format rule: `07/03/2019` is read **day first** (values like `23/01/2024` prove it).

## Transactions (`src/02_clean_transactions.py`)

| Problem | Count | Decision |
|---|---:|---|
| Three files, two schemas | 167,326 rows after union | Map 2023 legacy columns/values onto the 2024-25 schema |
| Duplicate sales | 500 (331 identical on every column; 169 differ only in `till_no`) | De-duplicate on `transaction_id` |
| No member id | 667 | Keep for store KPIs; excluded from member analysis (`is_anonymous`) |
| Member id not in members (orphans) | 496 | Keep for store KPIs; excluded from member analysis (`is_orphan`) |
| Returns (negative baskets) | 1,795 | Separate table (`returns.csv`); not netted off in member spend |
| Basket ~10x too high | 116 | Replace with value rebuilt from item lines (`value_corrected`) |
| Basket does not reconcile to lines (small +/-) | 1,328 | Keep value, set `reconcile_flag` (differences are mostly +/- a few thousand UGX) |
| Item count blank or zero | 827 | Rebuild from item lines |
| Timestamps outside 08:00-21:00 | 662 sales, 383 returns | Flag only; the date is used, the hour is not trusted. Returns are processed after closing, so their hours differ legitimately |
| Payment method blank | 1,637 sales | Set to `Unknown` |
| Voucher blank (2023, 2025) vs `NONE` (2024) | all | Standardise to `NONE` |
| 31 category spellings for 10 categories | ~14,100 lines | Trim, lower-case, `and` -> `&`, Title Case |

## Judgement calls worth defending in an interview

- **Returns:** analysing them separately keeps member spend honest *and* lets you examine returns by store. Netting them off would hide a store problem if there is one.
- **Orphans:** dropping them would understate store sales; keeping them in member analysis would invent members. So they are kept in store KPIs only.
- **10x errors:** fixed from item lines because the lines are an independent record of the same sale. Small mismatches are only flagged because there is no way to know which side is wrong.
- **District imputation:** acceptable for a store-level view, flagged so it can be excluded.
