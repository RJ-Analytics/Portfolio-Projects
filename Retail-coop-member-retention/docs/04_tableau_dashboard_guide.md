# Tableau dashboard - build guide

> **Status:** the data model and every calculation below are ready, but the `.twbx` workbook itself is **not** included in this repo.
> Build it from `tableau/exports/`, publish it to Tableau Public, then put the link in the README and a screenshot at
> `tableau/dashboard_preview.png`.

Tableau Public cannot connect to databases, so the dashboard is fed by the CSVs in `tableau/exports/` (all PII-free, all small).

## 1. Data sources and model

Create **four** data sources rather than forcing everything into one table - the files have different grains and a single
join would multiply rows.

| Data source | File(s) | Grain | Used for |
|---|---|---|---|
| Members | `members_master.csv` | one row per member | segments, churn risk, CRM audit, tenure |
| Stores | `monthly_store_kpis.csv` | store x month | map, sales and active-member trend |
| Cohorts | `cohort_retention.csv` | join month x months-since-join | retention heatmap |
| Tenure | `tenure_silence_rate.csv` | tenure month | early-tenure risk line |

Optional: add `category_mix.csv` and `campaign_performance.csv` for a second dashboard.

**Relationships vs joins vs unions (be ready to explain this):**
- *Relationship* (the default "noodle"): used if you add `stores.csv` to Members on `home_store_id = store_id` - it keeps each table at its own grain and only joins when a sheet needs both.
- *Join*: avoid here. Joining members to store-month rows would repeat each member once per month.
- *Union*: use it to stack files that share a schema (e.g. the 2024 and 2025 raw till exports). The 2023 export has different column names, so it needs the cleaning step first - that is why the dashboard reads cleaned exports.

## 2. Calculated fields (Members data source)

```
// Active in last 90 days
[Active 90d] :=  [Recency Days] <= 90

// Churn window parameter (create Parameter "Churn Window (days)": integer, 30-180, default 90)
[Silent Beyond Window] :=  [Recency Days] > [Churn Window (days)]

// Expected spend at risk (UGX)
[Spend At Risk] :=  [Churn Risk 92d] * [Monetary 12m]

// Share of 12-month spend by segment (LOD, ignores the segment filter on sheet)
[% of Spend] :=  SUM([Monetary 12m]) / SUM({ FIXED : SUM([Monetary 12m]) })

// Each member's total spend, computed once per member (useful if you later blend in transaction-level data)
[Member Spend LOD] :=  { FIXED [Member Id] : SUM([Monetary 12m]) }

// CRM says Active but the member has not bought in 90+ days
[Stale CRM] :=  [Crm Status Raw] = "Active" AND [Recency Days] > 90

// Readable risk labels, ordered
[Risk Band (sorted)] :=  CASE [Risk Band] WHEN "Very high" THEN 4 WHEN "High" THEN 3 WHEN "Medium" THEN 2 ELSE 1 END
```

**Sets:** create a set `Priority segments` on `Segment` containing *At risk*, *Can't lose them*, *About to sleep*; use it as a filter and as a colour (In/Out).

## 3. Sheets to build

| # | Sheet | How |
|---|---|---|
| 1 | **KPI tiles** | `COUNTD(IF [Active 90d] THEN [Member Id] END)`, `% Stale CRM`, `SUM([Spend At Risk])`, `% Very high risk` |
| 2 | **RFM segments** | Bars: Segment on rows, `% of Spend` and `COUNTD([Member Id])` as two bars (dual axis or two sheets side by side); colour by `Priority segments` set |
| 3 | **Churn risk by tenure band** | Tenure Band on columns (sort 0-3 m ... 49+ m), average `Churn Risk 92d` as bars, reference line at overall mean |
| 4 | **Cohort retention heatmap** | Cohorts source: Cohort on rows, K on columns, `AVG([Retention])` as colour (sequential, format as %), square marks |
| 5 | **Early-tenure silence** | Tenure month on columns, `[Silence Rate Next3m]` as a line, shaded reference band for months 0-2 |
| 6 | **Store map** | Stores source: Longitude / Latitude, size = `SUM([Net Sales Ugx])`, colour = average basket; tooltip with active members |
| 7 | **Sales and active members trend** | Dual axis: `SUM(Net Sales Ugx)` bars + `SUM(Active Members)` line by Year-Month |
| 8 | **Priority call list** | Table: Member Id, Segment, Churn Risk 92d, Monetary 12m, Store Name; filter to Very high / High; sort by `Spend At Risk` |

## 4. Dashboard layout (1200 x 800 px, "Automatic" size off)

```
+--------------------------------------------------------------+
| Title + one-sentence takeaway + "simulated data" label        |
+----------+----------+----------+----------+------------------+
| KPI 1    | KPI 2    | KPI 3    | KPI 4    | Filters:         |
|          |          |          |          | Store, Tier,     |
+----------+----------+----------+----------+ Join channel,    |
| RFM segments (2)    | Tenure vs risk (3)  | Risk band        |
+---------------------+---------------------+------------------+
| Cohort heatmap (4)  | Early-tenure (5)    | Store map (6)    |
+---------------------+---------------------+------------------+
| Priority call list (8)  (appears when a segment is selected)  |
+--------------------------------------------------------------+
```

**Actions:**
1. *Filter* - selecting a bar in sheet 2 filters sheets 3, 6 and 8 to that segment.
2. *Highlight* - hovering a store on the map highlights that store in the trend sheet.
3. *Parameter control* - show the `Churn Window (days)` slider; sheet 2's "silent beyond window" count responds.

**Design rules that make it look professional:** one colour for "normal", one accent for "needs attention"; no 3-D, no pie charts;
label axes in plain English; put the *answer* in the title ("New members churn almost twice as fast as members of 13+ months").

## 5. Publish

1. Save as a packaged workbook (`.twbx`) - File > Save to Tableau Public.
2. Copy the public URL into README.md (search for `TABLEAU_PUBLIC_URL`).
3. Take a full-size screenshot and save it as `tableau/dashboard_preview.png`; uncomment the image line in the README.
4. Put a "Simulated data" note in the dashboard footer.

## 6. Field reference (`members_master.csv`)

| Field | Meaning |
|---|---|
| `recency_days`, `frequency_12m`, `monetary_12m` | days since last purchase, purchases and net UGX spend in the 12 months to 31 Dec 2025 |
| `R`, `F`, `M`, `rfm_score` | quintile scores 1-5 and their concatenation (members who bought in the last 12 months only) |
| `segment` | rule-based RFM segment |
| `recency_status` | Bought <=90d / Quiet 91-180d / Quiet >180d / Never purchased |
| `churn_risk_92d`, `risk_band` | model probability of **no purchase in the next 92 days** (members active in the last 180 days only; blank otherwise) |
| `tenure_months`, `tenure_band` | months since the (repaired) join date at 31 Dec 2025 |
| `crm_status_raw` | the hand-maintained CRM flag, kept only for auditing |
