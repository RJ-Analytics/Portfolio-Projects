# Step-by-step build guide

This is the order the project was built in. Follow it to reproduce the work, or to rebuild it with your own data.
Every step has **what you do**, **why it matters**, **where the code is** and **what you should see** when it works.

> Quick path: `pip install -r requirements.txt && python run_all.py` runs steps 2-7 in about 40 seconds.

---

## Step 0 - Frame the question before touching data

**Business question:** the co-op's marketing team spent its retention budget on long-tenured members. Was that the right group?

Turn it into things you can measure:

| Sub-question | Measure | Step |
|---|---|---|
| Who is actually at risk? | churn rate by tenure band, cohort curves | 3 |
| Where is the value? | share of spend by segment | 4 |
| Can we find at-risk members better than "long tenure"? | churn model vs tenure-only targeting | 5 |
| Did the welcome-offer change help? | 91-180 day silence, before vs after 3 Mar 2025 | 3 |

Write the churn definition down *now* (see `docs/03_churn_definition.md`) so you do not bend it to fit the result later.

---

## Step 1 - Set up the repo and look at the data

1. Create the folders (`data/raw`, `src`, `sql`, `docs`, `reports`, `tableau`).
2. Put the raw files in `data/raw/`. **Never edit them** - every fix happens in code so the work is reproducible.
3. Profile before cleaning: value counts of every text column, date formats, row counts per file, schema differences between yearly files.

You should notice: the 2023 till export uses a different schema (see `docs/02_cleaning_decisions.md`), and dates arrive in three formats.

---

## Step 2 - Clean the data (`src/01_clean_members.py`, `src/02_clean_transactions.py`)

**What:** standardise, de-duplicate, repair, flag. Log every change with a count.

**Why:** a churn number built on 85 duplicate members, 500 duplicate sales and 116 baskets ten times too large is wrong in ways nobody can see.

Key moves:
- Union three yearly files after mapping the legacy schema (member_no -> `M` + 5 digits, store name -> ID, `dd/mm/yyyy hh:mm` -> timestamp, `"63,200"` -> number, pay codes -> names).
- De-duplicate **on the key** (`transaction_id`), not on whole rows - 169 duplicates differed only in `till_no`.
- Split returns (negative baskets) into their own table.
- Separate *anonymous* sales (no member id) from *orphan* sales (id not in members); keep both for store KPIs, exclude both from member analysis.
- Reconcile every basket to its item lines; correct the 116 that are ~10x too high, **flag** (not alter) the 1,328 small mismatches.

**You should see:** `reports/cleaning_log_members.csv` and `reports/cleaning_log_transactions.csv`, and counts that match the checklist in `data/raw/DATA_README.md`.

---

## Step 3 - Build SQL views of the same logic (`sql/`)

**What:** load cleaned data into MySQL and re-express the key logic in SQL: anti-joins, `LAG()` purchase gaps, `NTILE` RFM, cohort tables, the welcome-offer test.

**Why:** analysts are expected to do this in SQL; it also gives an independent check on the Python.

How to run: `python src/07_export_sql_ready.py`, then run `sql/01_schema_and_load.sql` ... `07_...sql` in order.
How it was checked: `python tests/validate_sql_on_sqlite.py` runs the same scripts on SQLite with tiny function shims and compares 23 results to pandas (all pass). That is a logic check, **not** a MySQL run.

---

## Step 4 - Cohorts, tenure and survival (`src/03_cohorts_and_tenure.py`)

1. **Tenure bands** at a snapshot date: churn rate, share of members, share of churners, share of spend.
2. **Cohort retention**: for members who joined inside the data window, % active in each month after joining.
3. **Kaplan-Meier** time to the first 90-day silence (implemented by hand - no extra package), split by join channel.
4. **Welcome-offer comparison**: members joining after 3 Mar 2025 vs matched earlier windows, two-proportion z-test with confidence interval.

**You should see:** figures `01`-`04` in `reports/figures/` and tables in `reports/tables/`.

---

## Step 5 - RFM segmentation (`src/04_rfm_segmentation.py`)

1. Compute recency, 12-month frequency and 12-month spend per member.
2. Score each 1-5 with rank-based quintiles (ranking first stops heavy ties from collapsing bins).
3. Map score combinations to named segments with explicit, ordered rules.
4. **Audit the CRM status flag** against actual purchases.

**You should see:** `tableau/exports/rfm_segment_summary.csv`, figure `05`, and the CRM-vs-recency table.

---

## Step 6 - Feature engineering and churn model (`src/features.py`, `src/05_churn_model.py`)

1. Build every feature **as of a snapshot date** using only earlier transactions (this prevents leakage).
2. Population: members who bought in the 180 days before the snapshot.
3. Target: no purchase in the next 92 days.
4. Split **by time**: train on quarterly snapshots Mar 2024-Mar 2025, validate on 30 Jun 2025 (choose hyper-parameters), refit, then test **once** on 30 Sep 2025 (outcome Oct-Dec 2025).
5. Compare a logistic regression with gradient boosting, plus one-feature baselines.
6. Evaluate with AUC, PR-AUC, Brier score, calibration and decile lift - not accuracy.
7. Explain: standardised logistic coefficients and permutation importance.
8. Turn it into a decision: compare targeting policies at the same contact budget.

**You should see:** test AUC about 0.72, a decile chart that rises monotonically, and `reports/tables/targeting_policy_comparison.csv`.

---

## Step 7 - Export tidy tables for Tableau (`src/06_export_for_tableau.py`)

Write small, tidy, PII-free tables to `tableau/exports/`: `members_master`, `monthly_store_kpis`, `category_mix`, `campaign_performance`, `cohort_retention`, `tenure_silence_rate`, `rfm_segment_summary`, `stores`.

---

## Step 8 - Build the dashboard (`docs/04_tableau_dashboard_guide.md`)

Follow that guide. Publish to Tableau Public, then save a screenshot to `tableau/dashboard_preview.png`.

---

## Step 9 - Write the case study (`README.md`)

Lead with the answer. One paragraph of business context, the headline findings with numbers, what you recommend, how sure you are (limitations), then the method. Put charts in the README so a recruiter sees results without cloning anything.

---

## Step 10 - Publish (`docs/05_github_publishing_guide.md`)

Create the repo, push, add topics, pin it to your profile, link the dashboard.
