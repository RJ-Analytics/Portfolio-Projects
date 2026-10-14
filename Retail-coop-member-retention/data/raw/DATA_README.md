# Project 1 — Retail co-op member retention (simulated data)

> **All data here is synthetic.** Names, phone numbers, emails and transactions are randomly generated. Any resemblance to real people is coincidence. Label the case study as "simulated data" on your portfolio.

**Brief (from your site):** a retail co-op with 12,400 members. Marketing spent its retention budget on long-tenured members. Was that the right group? Join three years of till data to the membership table, engineer recency / frequency / category-spread features, run RFM segmentation, cohort analysis and a churn model, and feed a Tableau dashboard.

**Setting:** 8 stores in Central and Eastern Uganda. Amounts are in UGX (whole shillings). Till data covers **1 Jan 2023 – 31 Dec 2025**. Members joined between 2018 and Dec 2025, so older members have history that starts before your data window.

---

## Files

| File | Rows | Grain |
|---|---|---|
| `members.csv` | 12,485 (12,400 unique members + 85 duplicate rows) | one row per membership record |
| `till_exports/transactions_2023.csv` | 42,484 | one row per till transaction (**legacy export format**) |
| `till_exports/transactions_2024.csv` | 56,461 | one row per till transaction |
| `till_exports/transactions_2025.csv` | 68,381 | one row per till transaction (adds `till_no`) |
| `transaction_items.csv` | 515,866 | one row per category line within a transaction |
| `stores.csv` | 8 | one row per store (has latitude/longitude) |
| `campaigns.csv` | 9 | one row per voucher campaign |

## How the tables join

```
members.member_id ──< transactions.member_id            (2023 file: member_no, numeric, no "M" prefix)
members.home_store_id ─> stores.store_id
transactions.store_id ─> stores.store_id                (2023 file: store NAME, not ID)
transactions.transaction_id ──< transaction_items.transaction_id
transactions.voucher_code ─> campaigns.voucher_code
members.referred_by_member_id ─> members.member_id      (self-join)
```

## Data dictionary

**members.csv**

| Column | Notes |
|---|---|
| member_id | `M00001`–`M12400`, assigned in join order |
| full_name | mixed case, stray spaces, some "Surname, First" |
| gender | F / Female / female / M / Male / male / Unknown / blank |
| date_of_birth | text, three date formats, some blank or impossible |
| phone, email | mixed formats, some missing or invalid |
| district | Kampala, Wakiso, Mukono, Jinja, Buikwe, Mpigi (with typos) |
| home_store_id | store where the member signed up |
| join_date | text, three date formats |
| join_channel | In-store, Referral, Online, Event, Employer scheme (with variants) |
| referred_by_member_id | only for some Referral members |
| household_size | integer, with gaps and impossible values |
| membership_tier | Standard / Silver / Gold (casing varies) |
| marketing_opt_in | Y/Yes/1/TRUE and N/No/0/FALSE mixed |
| crm_status | Active / Lapsed / Cancelled — **updated by hand, so often stale** |

**transactions (2024 / 2025 format)**

| Column | Notes |
|---|---|
| transaction_id | `T` + 2-digit year + 6-digit sequence |
| member_id | blank for some tills; a few IDs don't exist in members |
| store_id | ST01–ST08 |
| txn_datetime | `YYYY-MM-DD HH:MM:SS` |
| items_count | units on the basket |
| basket_value_ugx | **net** amount paid, after discount. **Negative = return** |
| payment_method | Cash, MTN MoMo, Airtel Money, Card, Co-op Wallet |
| voucher_code | 2024 uses the text `NONE`; 2025 uses blank |
| discount_ugx | discount applied (0 if none) |
| till_no | 2025 file only |

**transaction_items.csv:** `transaction_id, line_no, category, quantity, line_amount_ugx`. Line amounts are **gross**, so for a clean basket: `sum(line_amount_ugx) = basket_value_ugx + discount_ugx`.

## Legacy 2023 export: differences to handle

| 2023 file | Later files |
|---|---|
| `txn_id` | `transaction_id` |
| `member_no` (e.g. `4421`) | `member_id` (e.g. `M04421`) |
| `store` (name, some UPPERCASE) | `store_id` |
| `txn_ts` as `dd/mm/yyyy hh:mm` | ISO timestamp with seconds |
| `items` | `items_count` |
| `total_ugx` as text with commas (`"63,200"`) | `basket_value_ugx` as a number |
| `pay_method` codes: CASH, MOMO, AIRTEL, CARD, WALLET | full names |
| `voucher` (blank when none) | `NONE` in 2024, blank in 2025 |

## Cleaning checklist (problems deliberately injected)

Use these counts to confirm your cleaning caught everything.

**members**
- 85 duplicate member rows (same `member_id`; name case/spacing and phone prefix differ)
- ~4,235 names with casing, spacing or "Surname, First" problems
- Date of birth: 496 blank, 99 set to `1900-01-01`, 37 in the future; dates in 3 formats
- Join date: 25 blank; **25 members whose join_date is after their first purchase**; dates in 3 formats
- Phone: 372 blank, 124 too short; 5 different formats
- Email: 5,914 blank, 236 malformed
- District: 1,014 typos, trailing spaces, UPPERCASE or blank
- Gender: ~4,700 non-standard labels; join_channel: ~1,150 variants or blank
- Household size: 744 blank, 62 impossible (0, 25, 99)
- `marketing_opt_in` uses 8 different codes
- `crm_status` is unreliable: many lapsed members are still marked Active
- ~520 members have **no transactions at all** in 2023–2025

**transactions**
- 500 exact duplicate rows
- 1,793 returns (negative values): decide whether to exclude, net off, or analyse separately
- 500 `member_id`s that don't exist in members; 667 blank
- 1,668 blank `payment_method`; 500 blank and 333 zero `items_count` (with positive value)
- 116 basket values 10x too high; 1,334 baskets that don't reconcile to their item lines
- 667 timestamps between 02:00 and 05:59 (stores trade 08:00–21:00)
- Three files with different schemas to union

**transaction_items**
- ~14,100 category labels with case, trailing-space or wording variants (31 labels for 10 true categories)

## Definitions you'll need to choose

- **Snapshot date for modelling:** suggested 30 Sep 2025 for features and Oct–Dec 2025 for the outcome.
- **Active population:** consider restricting to members with a purchase in the prior 180 days.
- **Churn label:** a flat "no purchase in 90 days" mislabels members who naturally shop every 2–3 months. A member-relative gap, or a cohort/survival view, is more defensible. Whichever you choose, write it down in the case study.
- **Welcome offer change:** the welcome voucher moved from month 6 (`WELCOME6M`) to week 2 (`WELCOME2W`) on **3 March 2025**. Members who joined from that date form a natural comparison cohort.

## Ideas to exercise

**Preparation / cleaning:** union three yearly files with different schemas; standardise IDs and dates; trim and case-fix text; map store names to IDs; dedupe; handle orphan keys; reconcile baskets to lines; separate returns; flag and treat outliers.

**Features:** recency, frequency (30/90/365 days), average basket, category spread (distinct categories), voucher use, tenure, days between purchases, share of spend by category, home-store loyalty.

**SQL (MySQL):** window functions for purchase gaps (`LAG`), cohort tables by join month, RFM scoring with `NTILE`, anti-joins to find orphans and members with no purchases.

**Tableau:** relationships vs joins vs union; calculated fields and LODs (`{FIXED [Member ID]: ...}`); cohort retention heatmap; parameter for churn window; sets for RFM segments; dual-axis trend; map using store lat/long; dashboard actions and filters.

**Python / modelling:** logistic regression vs gradient boosting, train/test split by time, class balance, calibration, coefficient interpretation for a non-technical audience.

## Sanity checks from my own build (spoilers)

Don't read these until you've done your own analysis.

- Members with 2+ purchases in the last 90 days of 2025: about **41–42%**.
- At 31 Dec 2025: about 62% of members bought in the last 90 days, 11% in days 91–180, and 27% longer ago or never.
- Early-tenure risk (months 1–3) is roughly **3–4x** the monthly risk in later tenure bands; this shows most clearly in a cohort/survival view.
- Built into the data: Referral joiners, Gold/Silver tiers, broader category baskets and larger households churn less; younger members and the Wakiso Town store churn more.
- Members who joined after 3 March 2025 are less likely to go quiet in days 91–180 (about 32% vs 36% before), consistent with a modest improvement in early retention.
- A simple logistic model on recency, frequency, basket size, tenure and category spread reaches an AUC of about **0.71** on a 90-day outcome; expect similar numbers from a gradient-boosted baseline.
