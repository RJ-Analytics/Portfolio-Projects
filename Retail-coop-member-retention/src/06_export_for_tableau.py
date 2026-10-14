"""Step 6 - build the tidy, analysis-ready tables that feed the Tableau dashboard.

No names, phone numbers or emails are exported (data minimisation, even though the data is synthetic).
"""
import numpy as np
import pandas as pd
from config import RAW, PROCESSED, TABLEAU, DATA_END
from features import tenure_band

asof = pd.Timestamp(DATA_END)
stores = pd.read_csv(RAW / "stores.csv")
campaigns = pd.read_csv(RAW / "campaigns.csv")
tx = pd.read_csv(PROCESSED / "transactions_clean.csv", parse_dates=["txn_date"])
ret = pd.read_csv(PROCESSED / "returns.csv", parse_dates=["txn_date"])
items = pd.read_csv(PROCESSED / "items_clean.csv")
rfm = pd.read_csv(PROCESSED / "rfm_members.csv", parse_dates=["join_date"])
scores = pd.read_csv(PROCESSED / "churn_scores_2025_12_31.csv")

# ---------------- 1. member-level master table ---------------------------------
mm = rfm.merge(scores, on="member_id", how="left")
mm["tenure_months"] = ((asof - mm.join_date).dt.days / 30.44).round(1)
mm["tenure_band"] = tenure_band(mm.tenure_months).astype("string")
mm["age_band"] = pd.cut(mm.age_at_2025_end, [0, 24, 34, 44, 54, 120],
                        labels=["<25", "25-34", "35-44", "45-54", "55+"]).astype("string")
mm["store_name"] = mm.home_store_id.map(stores.set_index("store_id").store_name)
mm["crm_says_active_but_quiet_90d"] = (mm.crm_status_raw == "Active") & (mm.recency_days > 90)
keep = ["member_id", "gender", "age_at_2025_end", "age_band", "district", "home_store_id", "store_name", "join_date",
        "join_channel", "membership_tier", "household_size", "marketing_opt_in", "crm_status_raw", "tenure_months",
        "tenure_band", "recency_days", "frequency_12m", "monetary_12m", "R", "F", "M", "rfm_score", "segment",
        "recency_status", "churn_risk_92d", "risk_band", "crm_says_active_but_quiet_90d"]
mm[keep].to_csv(TABLEAU / "members_master.csv", index=False)

# ---------------- 2. monthly store KPIs (map + trend) --------------------------
tx["is_member_sale"] = tx.member_id_valid.notna()
k = (tx.groupby(["year_month", "store_id"])
       .agg(transactions=("transaction_id", "size"), member_transactions=("is_member_sale", "sum"),
            net_sales_ugx=("basket_value_ugx", "sum"), discount_ugx=("discount_ugx", "sum"),
            active_members=("member_id_valid", "nunique")).reset_index())
r = ret.groupby(["year_month", "store_id"]).agg(returns=("transaction_id", "size"),
                                               returns_value_ugx=("basket_value_ugx", "sum")).reset_index()
k = k.merge(r, how="left", on=["year_month", "store_id"]).fillna({"returns": 0, "returns_value_ugx": 0})
k["avg_basket_ugx"] = k.net_sales_ugx / k.transactions
k = k.merge(stores[["store_id", "store_name", "district", "region", "store_type", "latitude", "longitude"]], on="store_id")
k.to_csv(TABLEAU / "monthly_store_kpis.csv", index=False)

# ---------------- 3. category mix -----------------------------------------------
c = items.merge(tx[["transaction_id", "year_month", "store_id", "member_id_valid"]], on="transaction_id")
cm = (c.groupby(["year_month", "store_id", "category"])
        .agg(gross_sales_ugx=("line_amount_ugx", "sum"), units=("quantity", "sum"),
             member_lines=("member_id_valid", lambda s: s.notna().sum())).reset_index())
cm.to_csv(TABLEAU / "category_mix.csv", index=False)

# ---------------- 4. voucher / campaign performance ------------------------------
base_avg = tx[tx.voucher_code == "NONE"].basket_value_ugx.mean()
v = (tx[tx.voucher_code != "NONE"].groupby("voucher_code")
       .agg(redemptions=("transaction_id", "size"), net_sales_ugx=("basket_value_ugx", "sum"),
            discount_given_ugx=("discount_ugx", "sum"), avg_basket_ugx=("basket_value_ugx", "mean"),
            members=("member_id_valid", "nunique")).reset_index())
v["avg_basket_no_voucher_ugx"] = base_avg
v["basket_uplift_pct"] = (v.avg_basket_ugx / base_avg - 1) * 100
v = v.merge(campaigns[["voucher_code", "campaign_name", "campaign_type", "start_date", "end_date", "discount_value"]], on="voucher_code", how="left")
v.to_csv(TABLEAU / "campaign_performance.csv", index=False)

stores.to_csv(TABLEAU / "stores.csv", index=False)
print("Exports written to tableau/exports:")
for p in sorted(TABLEAU.glob("*.csv")):
    print(f"  {p.name:32s} {sum(1 for _ in open(p)) - 1:>8,} rows  {p.stat().st_size/1e6:5.2f} MB")
print("\nVoucher performance:\n", v[["voucher_code", "redemptions", "discount_given_ugx", "basket_uplift_pct"]].round(1).to_string(index=False))
