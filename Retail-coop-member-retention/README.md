# Retail Co-op Member Retention: who is really at risk?

**Python · SQL (MySQL) · Tableau · scikit-learn** | Case study on **simulated data** (8 stores, 12,400 members, 165,000 till transactions, UGX)

> **Simulated data.** Every name, phone number, email and transaction in this project is randomly generated. Any resemblance to real people or a real co-op is coincidence.

| | |
|---|---|
| **Author** | Watmon Kenneth - *add GitHub / LinkedIn / email here* |
| **Dashboard** | `TABLEAU_PUBLIC_URL` *(see [docs/04](docs/04_tableau_dashboard_guide.md) to build it)* |
| **Reproduce** | `pip install -r requirements.txt && python run_all.py` (about 40 seconds) |

<!-- ![Dashboard preview](tableau/dashboard_preview.png) -->

---

## The business question

A retail co-op with 12,400 members spent its retention budget on **long-tenured members**. Was that the right group?

## The short answer

**Long tenure is a poor way to choose who to spend retention money on.** Members are most likely to go quiet in their first six months, and after the first year tenure tells you almost nothing. Purchase behaviour does far better, and the best target list depends on whether you want to save *customers* or save *revenue*.

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **New members are the riskiest.** | Churn (member-relative) is **27%** in months 0-3 and **24%** in months 4-6, versus **15-16%** for every band from 13 months up. |
| 2 | **After month 12, tenure stops mattering.** | 13-24, 25-48 and 49+ month bands all churn at 15.3-15.7%. Tenure alone separates churners from stayers barely better than a coin flip (**AUC 0.52**). |
| 3 | **Targeting long-tenured members catches no more churners than random picking.** | At the same contact budget (20% of active members): long-tenured pick reaches **19%** of churners, random reaches **20%**, the model's top 20% reaches **38%**. |
| 4 | **But "save the churners" and "save the money" are different lists.** | The model's top 20% by risk reaches only 18% of churner spend, because low-frequency members are low-spend. Ranking by **risk x spend** reaches **44%** of churner spend (vs 23% for the tenure rule). |
| 5 | **Many members are one-and-done.** | **26%** of joiners make no purchase in days 1-90 after the join date. Cohorts drop from 92% active in the join month to 44% in month 1 and settle near 33%. |
| 6 | **The week-2 welcome offer looks helpful, with caution.** | Members joining after 3 Mar 2025 were less likely to go quiet in days 91-180: **32.0% vs 37.5%** in the same months of 2024 (-5.4 pts, 95% CI -10.1 to -0.8, p = 0.02). Observational before/after, not an experiment. |
| 7 | **The hand-kept CRM status is unreliable.** | Of 11,081 members marked "Active", **3,394 (31%)** have not bought in 90+ days; 2,072 (19%) not in 180+ days. |
| 8 | **Value is concentrated.** | *Champions* are 19% of members but **46% of spend**; *At risk* + *Can't lose them* are 12% of members and 15% of spend. 62% of members bought in the last 90 days; 42% bought twice or more. |

### Tenure vs risk (snapshot 30 Sep 2025, members active in the prior 180 days)

![Churn by tenure band](reports/figures/01_tenure_band_churn.png)

| Tenure | Active members | Churn (member-relative) | Churn (flat 92-day) | % of churners | % of 12-m spend |
|---|---:|---:|---:|---:|---:|
| 0-3 m | 575 | 27.1% | 27.5% | 10.7% | 1.7% |
| 4-6 m | 548 | 24.1% | 26.8% | 9.0% | 3.0% |
| 7-12 m | 1,035 | 16.2% | 23.5% | 11.5% | 11.3% |
| 13-24 m | 1,985 | 15.4% | 21.1% | 20.9% | 24.9% |
| 25-48 m | 2,880 | 15.3% | 21.7% | 30.2% | 37.9% |
| 49+ m | 1,658 | 15.7% | 21.6% | 17.8% | 21.2% |

Long-tenured members (25+ months) are 52% of active members, 59% of spend and 48% of churners - they matter because they are *many*, not because they are *riskier*.

### Cohorts: how fast do new members fall away?

![Cohort retention heatmap](reports/figures/02_cohort_retention_heatmap.png)

![Time to first 90-day silence by channel](reports/figures/04_km_by_channel.png)

### RFM segments

![RFM segments](reports/figures/05_rfm_segments.png)

---

## The churn model

Predicts whether an *active* member makes **no purchase in the next 92 days**. Features use only data before the snapshot; train on quarterly snapshots (Mar 2024 - Mar 2025), tune on 30 Jun 2025, **test once** on 30 Sep 2025 (outcome Oct-Dec 2025).

| Model (test snapshot) | AUC | PR-AUC | Brier | Top-10% lift | Top-20% captures |
|---|---:|---:|---:|---:|---:|
| Tenure only | 0.522 | | | | |
| Recency only | 0.634 | | | | |
| Logistic regression | 0.718 | 0.399 | 0.158 | 2.07x | 38% of churners |
| Gradient boosting | **0.721** | 0.403 | 0.157 | 2.15x | 38% of churners |

Base churn rate in the test period: 22.5%. Churn in the highest-risk decile was **48%**; in the lowest decile **2%**.

![Model evaluation](reports/figures/06_model_evaluation.png)

What drives risk (permutation importance, gradient boosting): purchase **frequency** over 12 months by a wide margin, then **recency**, the member's **usual gap** between purchases, **membership tier** (Gold lowest risk) and 6-month frequency. Tenure, channel and demographics add very little once behaviour is known.

![Feature importance](reports/figures/07_feature_importance.png)

### Which members should retention target? (same budget: 20% of active members)

| Targeting rule | Churners reached | Churner spend reached |
|---|---:|---:|
| Long-tenured members (25+ m), random pick | 19% | 23% |
| Random 20% | 20% | 21% |
| Top 20% by model risk | **38%** | 18% |
| Top 20% by risk x spend | 20% | **44%** |

---

## Recommendations

1. **Stop using tenure as the targeting rule.** Use a monthly list ranked by churn risk x spend (to protect revenue) and a second list ranked by risk alone (to protect member count).
2. **Build a first-90-days journey.** A quarter of new members never return within 90 days; a second-visit nudge in the first 30-60 days targets the highest-risk group at the lowest cost.
3. **Replace the manual CRM status** with a rule: recency against the member's own cadence.
4. **Test, don't assume.** Keep a randomised hold-out group when sending retention offers. This data cannot say whether any offer *causes* retention, only who is likely to leave.
5. **Keep the week-2 welcome SMS** but confirm it with a proper A/B test.

## Limitations (read before quoting a number)

- **Simulated data.** Patterns were built into the data, so real-world effects may be weaker or different.
- **No treatment data.** The model ranks risk; it does not measure which members *respond* to an offer. The budget amount and who received past offers are not in the data.
- **The welcome-offer result is a before/after comparison.** Seasonality was handled by matching months, but other changes at the same time cannot be ruled out.
- **Probabilities drift.** The model's average predicted risk on the test quarter is about 4 points above the observed rate (26% vs 22.5%) because Oct-Dec churn was lower than in training quarters. Ranking holds (AUC); absolute probabilities need recalibrating each quarter.
- **Churn is behavioural.** "Silent for 92 days" is not a cancellation; some silent members return.
- **49 join dates were repaired** from first-purchase dates, and 186 blank districts were filled from the home store (flagged in the data).
- **SQL was cross-checked, not run on MySQL here.** The scripts target MySQL 8; 23 results were reconciled to pandas by running the same scripts on SQLite with small function shims (`tests/validate_sql_on_sqlite.py`).
- **The Tableau workbook is not included** - the guide and all inputs are; build and publish it yourself.

---

## How the project is organised

```
retail-coop-member-retention/
├── README.md                    <- you are here
├── run_all.py                   <- runs the whole pipeline
├── requirements.txt
├── data/
│   └── raw/                     <- original files (never edited) + DATA_README.md
├── src/
│   ├── config.py, utils.py, features.py, plot_style.py
│   ├── 01_clean_members.py
│   ├── 02_clean_transactions.py
│   ├── 03_cohorts_and_tenure.py
│   ├── 04_rfm_segmentation.py
│   ├── 05_churn_model.py
│   ├── 06_export_for_tableau.py
│   └── 07_export_sql_ready.py
├── sql/                         <- MySQL 8: schema, anti-joins, LAG gaps, NTILE RFM, cohorts, welcome test
├── tests/validate_sql_on_sqlite.py
├── reports/
│   ├── figures/                 <- charts used in this README
│   ├── tables/                  <- result tables (CSV)
│   └── cleaning_log_*.csv       <- every cleaning step with row counts
├── tableau/exports/             <- tidy, PII-free tables for the dashboard
└── docs/
    ├── 01_step_by_step_guide.md
    ├── 02_cleaning_decisions.md
    ├── 03_churn_definition.md
    ├── 04_tableau_dashboard_guide.md
    └── 05_github_publishing_guide.md
```

## Method in one paragraph per step

1. **Clean** - union three till exports (two schemas), standardise IDs, dates and text, de-duplicate on keys, split returns, separate anonymous from orphan sales, correct 116 baskets 10x too high, flag 1,328 that do not reconcile to item lines. Every step is logged with counts ([docs/02](docs/02_cleaning_decisions.md)).
2. **SQL** - anti-joins for orphans and never-purchased members, `LAG()` purchase gaps and a per-member median gap, `NTILE` RFM scores, cohort retention, and the welcome-offer test.
3. **Cohorts and survival** - tenure bands, join-month retention heatmap, Kaplan-Meier time to first 90-day silence, two-proportion test for the welcome-offer change.
4. **RFM** - rank-based quintiles, ordered rules for ten segments, audit of the CRM flag.
5. **Churn model** - leak-free snapshot features, time-based split, logistic regression vs gradient boosting, calibration, lift, explanation and a targeting-policy comparison ([docs/03](docs/03_churn_definition.md)).
6. **Dashboard** - eight tidy tables and a build guide with calculated fields, a parameter, a set, LOD expressions, a map and dashboard actions ([docs/04](docs/04_tableau_dashboard_guide.md)).

## Skills demonstrated

Data cleaning and reconciliation · multi-schema unions · SQL window functions (`LAG`, `NTILE`, `ROW_NUMBER`) and anti-joins · RFM · cohort and survival analysis · feature engineering without leakage · time-based model validation · calibration and lift · translating a model into a decision · data minimisation · reproducible pipelines · Tableau design.

## Running it

```bash
pip install -r requirements.txt     # pandas, numpy, scikit-learn, matplotlib (tested on Python 3.12)
python run_all.py                   # clean -> analyse -> model -> exports
python tests/validate_sql_on_sqlite.py   # optional: reconcile SQL to pandas

# MySQL 8 (optional)
mysql --local-infile=1 -u <user> -p < sql/01_schema_and_load.sql
# then run sql/02 ... sql/07 in order
```

## Data

`data/raw/` holds the original synthetic files; see [`data/raw/DATA_README.md`](data/raw/DATA_README.md) for the table descriptions and the list of deliberately injected data problems, which I used as a checklist for the cleaning step. All analysis results in this README were computed by the code in this repo.

## Licence

MIT - see [LICENSE](LICENSE).
