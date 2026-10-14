"""Step 2 - union the three till exports, standardise, de-duplicate and reconcile.

Input : data/raw/till_exports/*.csv, transaction_items.csv, stores.csv, members_clean.csv
Output: data/processed/transactions_clean.csv, items_clean.csv, returns.csv,
        reports/cleaning_log_transactions.csv
"""
import numpy as np
import pandas as pd
from config import RAW, PROCESSED, ROOT, TRADING_OPEN_HOUR, TRADING_CLOSE_HOUR

log = []


def note(step, detail, n):
    log.append({"step": step, "detail": detail, "rows_affected": int(n)})
    print(f"[{step}] {detail}: {int(n):,}")


stores = pd.read_csv(RAW / "stores.csv")
members = pd.read_csv(PROCESSED / "members_clean.csv", usecols=["member_id"])
rd = lambda p: pd.read_csv(p, dtype=str, keep_default_na=False)

# --- 1. Harmonise the legacy 2023 schema to the 2024/2025 schema -----------
t23 = rd(RAW / "till_exports" / "transactions_2023.csv")
name_to_id = {n.lower(): i for n, i in zip(stores.store_name, stores.store_id)}
pay_map = {"CASH": "Cash", "MOMO": "MTN MoMo", "AIRTEL": "Airtel Money",
           "CARD": "Card", "WALLET": "Co-op Wallet", "": ""}
t23 = pd.DataFrame({
    "transaction_id": t23.txn_id,
    "member_id": "M" + t23.member_no.str.strip().str.zfill(5).where(t23.member_no.str.strip() != "", None),
    "store_id": t23.store.str.strip().str.lower().map(name_to_id),
    "txn_datetime": pd.to_datetime(t23.txn_ts, format="%d/%m/%Y %H:%M"),
    "items_count": t23["items"],
    "basket_value_ugx": t23.total_ugx.str.replace(",", "", regex=False),
    "payment_method": t23.pay_method.map(pay_map),
    "voucher_code": t23.voucher,
    "discount_ugx": t23.discount_ugx,
    "till_no": "",
})
t23.loc[t23.member_id.isna(), "member_id"] = ""
assert t23.store_id.notna().all(), "unmapped store names in 2023"

frames = [t23]
for y in (2024, 2025):
    t = rd(RAW / "till_exports" / f"transactions_{y}.csv")
    if "till_no" not in t:
        t["till_no"] = ""
    t["txn_datetime"] = pd.to_datetime(t.txn_datetime, format="%Y-%m-%d %H:%M:%S")
    frames.append(t)
tx = pd.concat(frames, ignore_index=True)
note("union", "rows after unioning 3 files", len(tx))

# --- 2. Types and standard values ------------------------------------------
for c in ("items_count", "basket_value_ugx", "discount_ugx"):
    tx[c] = pd.to_numeric(tx[c].replace("", np.nan), errors="coerce")
tx["till_no"] = pd.to_numeric(tx.till_no.replace("", np.nan), errors="coerce")
tx["voucher_code"] = tx.voucher_code.str.strip().replace("", "NONE")   # NONE == no voucher in every year
tx["payment_method"] = tx.payment_method.replace("", "Unknown")
tx["member_id"] = tx.member_id.str.strip().replace("", pd.NA)

# --- 3. Duplicates ------------------------------------------------------------
# Every duplicate is the same sale re-exported. In 2025 the copy can differ in till_no
# only (169 pairs), so a whole-row drop_duplicates() misses them: de-duplicate on the key.
n_exact = tx.duplicated().sum()
n = tx.transaction_id.duplicated().sum()
note("dedupe", "duplicates identical on every column", n_exact)
tx = tx.drop_duplicates("transaction_id", keep="first").copy()
note("dedupe", "duplicate transaction_ids dropped (incl. copies differing only in till_no)", n)
assert tx.transaction_id.is_unique

# --- 4. Member keys: anonymous vs orphan -----------------------------------
tx["is_anonymous"] = tx.member_id.isna()
tx["is_orphan"] = tx.member_id.notna() & ~tx.member_id.isin(members.member_id)
note("keys", "till sales with no member id (kept for store KPIs)", tx.is_anonymous.sum())
note("keys", "member ids not found in members (orphans, excluded from member analysis)", tx.is_orphan.sum())
tx["member_id_valid"] = tx.member_id.where(~tx.is_orphan)

# --- 5. Item lines: fix the 31 category labels -> 10 -----------------------
it = pd.read_csv(RAW / "transaction_items.csv")
raw_labels = it.category.nunique()
it["category"] = (it.category.str.strip().str.lower()
                  .str.replace(" and ", " & ", regex=False).str.title()
                  .str.replace("Dry Goods & Grains", "Dry Goods & Grains"))
note("items", f"category labels {raw_labels} -> {it.category.nunique()}", len(it))
assert it.category.nunique() == 10, it.category.unique()
it = it[it.transaction_id.isin(tx.transaction_id)].copy()   # drop lines of removed duplicates only if orphaned

# --- 6. Reconcile basket value to item lines --------------------------------
# line_amount_ugx is GROSS; for a clean basket: sum(lines) = basket_value + discount
agg = it.groupby("transaction_id").agg(lines_gross=("line_amount_ugx", "sum"),
                                       lines_units=("quantity", "sum"),
                                       n_categories=("category", "nunique")).reset_index()
tx = tx.merge(agg, on="transaction_id", how="left")
tx["expected_net"] = tx.lines_gross - tx.discount_ugx
is_return = tx.basket_value_ugx < 0
tx["is_return"] = is_return
note("returns", "returns (negative baskets) split out", is_return.sum())

pos = ~is_return & tx.lines_gross.notna()
diff = (tx.basket_value_ugx - tx.expected_net).where(pos)
ratio = (tx.basket_value_ugx / tx.expected_net).where(pos)
tenx = pos & ratio.between(8, 12.5)
note("reconcile", "baskets ~10x too high -> corrected from item lines", tenx.sum())
tx["value_corrected"] = tenx
tx.loc[tenx, "basket_value_ugx"] = tx.loc[tenx, "expected_net"]

diff = (tx.basket_value_ugx - tx.expected_net).where(pos)
mism = pos & (diff.abs() > 1)
note("reconcile", "other baskets that still do not match their lines (flagged, value kept)", mism.sum())
tx["reconcile_flag"] = mism
tx["reconcile_diff_ugx"] = diff

# --- 7. items_count: blank or zero but with a positive basket ---------------
bad_items = (tx.items_count.isna() | (tx.items_count == 0)) & (tx.basket_value_ugx > 0)
note("items", "missing/zero item counts rebuilt from item lines", bad_items.sum())
tx.loc[bad_items, "items_count"] = tx.loc[bad_items, "lines_units"]

# --- 8. Out-of-hours timestamps (stores trade 08:00-21:00) ------------------
h = tx.txn_datetime.dt.hour
odd = (h < TRADING_OPEN_HOUR) | (h >= TRADING_CLOSE_HOUR)
tx["odd_hours_flag"] = odd
note("time", "timestamps outside trading hours flagged (date kept, hour not trusted)", odd.sum())

tx["txn_date"] = tx.txn_datetime.dt.normalize()
tx["year_month"] = tx.txn_datetime.dt.to_period("M").astype(str)
tx["gross_ugx"] = tx.basket_value_ugx + tx.discount_ugx

out_cols = ["transaction_id", "member_id", "member_id_valid", "store_id", "txn_datetime", "txn_date",
            "year_month", "items_count", "basket_value_ugx", "discount_ugx", "gross_ugx", "payment_method",
            "voucher_code", "till_no", "n_categories", "is_anonymous", "is_orphan", "is_return",
            "value_corrected", "reconcile_flag", "reconcile_diff_ugx", "odd_hours_flag"]
tx = tx[out_cols].sort_values("txn_datetime")

returns = tx[tx.is_return]
sales = tx[~tx.is_return]
sales.to_csv(PROCESSED / "transactions_clean.csv", index=False)
returns.to_csv(PROCESSED / "returns.csv", index=False)
it[it.transaction_id.isin(sales.transaction_id)].to_csv(PROCESSED / "items_clean.csv", index=False)
pd.DataFrame(log).to_csv(ROOT / "reports" / "cleaning_log_transactions.csv", index=False)
print(f"\nSaved {len(sales):,} sales and {len(returns):,} returns")
print("Net sales (UGX):", f"{sales.basket_value_ugx.sum():,.0f}")
