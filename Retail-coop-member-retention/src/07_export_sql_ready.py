"""Step 7 - write MySQL-friendly CSVs (0/1 booleans, \\N for NULL) into data/sql_ready/.

These are what sql/01_schema_and_load.sql loads. They are generated, so they are git-ignored.
"""
import pandas as pd
from config import RAW, PROCESSED, ROOT
from features import load_inputs

OUT = ROOT / "data" / "sql_ready"
OUT.mkdir(exist_ok=True)
members, tx, items = load_inputs()          # members carry the repaired join_date
all_tx = pd.read_csv(PROCESSED / "transactions_clean.csv", parse_dates=["txn_date", "txn_datetime"])
it = pd.read_csv(PROCESSED / "items_clean.csv")


def write(df, name):
    df = df.copy()
    for c in df.columns:
        if df[c].dtype == bool:
            df[c] = df[c].astype(int)
    df.to_csv(OUT / name, index=False, na_rep="\\N")
    print(f"{name:26s} {len(df):>8,} rows")


m = members[["member_id", "gender", "district", "home_store_id", "join_date", "join_channel", "referred_by_member_id",
             "household_size", "membership_tier", "marketing_opt_in", "crm_status_raw", "age_at_2025_end"]].copy()
m["marketing_opt_in"] = m.marketing_opt_in.map({True: 1, False: 0})
write(m, "members.csv")
write(pd.read_csv(RAW / "stores.csv"), "stores.csv")
write(pd.read_csv(RAW / "campaigns.csv"), "campaigns.csv")
t = all_tx[["transaction_id", "member_id", "member_id_valid", "store_id", "txn_datetime", "txn_date", "items_count",
            "basket_value_ugx", "discount_ugx", "payment_method", "voucher_code", "reconcile_flag", "odd_hours_flag"]]
write(t, "transactions.csv")
write(it, "transaction_items.csv")
