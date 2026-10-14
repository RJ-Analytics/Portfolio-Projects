"""Feature engineering shared by the RFM, cohort and churn scripts.

Everything is computed AS OF a snapshot date - only transactions on or before the
snapshot are used - so the same function can build leak-free training and test sets.
"""
import numpy as np
import pandas as pd
from config import PROCESSED, ACTIVE_LOOKBACK_DAYS


def load_inputs():
    """Load cleaned tables; keep only sales that belong to a real member."""
    members = pd.read_csv(PROCESSED / "members_clean.csv",
                          parse_dates=["join_date", "date_of_birth"])
    tx = pd.read_csv(PROCESSED / "transactions_clean.csv", parse_dates=["txn_date"])
    items = pd.read_csv(PROCESSED / "items_clean.csv")
    tx = tx[tx.member_id_valid.notna()].copy()
    tx["member_id"] = tx.member_id_valid
    # category lines for member sales, with the date attached
    items = items.merge(tx[["transaction_id", "member_id", "txn_date"]], on="transaction_id")

    # join_date repair: blank, or later than the first purchase -> use first purchase date
    first = tx.groupby("member_id").txn_date.min()
    members["first_purchase_in_window"] = members.member_id.map(first)
    bad = members.join_date.isna() | (members.join_date > members.first_purchase_in_window)
    members["join_date_repaired"] = bad & members.first_purchase_in_window.notna()
    members.loc[members.join_date_repaired, "join_date"] = members.first_purchase_in_window
    return members, tx.sort_values(["member_id", "txn_date"]), items


def build_features(members, tx, items, snapshot, horizon_days=92):
    """One row per member who was ACTIVE at the snapshot (bought in the last 180 days).

    Returns features plus two outcome labels measured in (snapshot, snapshot + horizon]:
      churn_flat      - no purchase at all in the outcome window
      churn_relative  - no purchase in the window AND the silence is longer than
                        2x the member's own usual gap (so natural slow shoppers are not mislabelled)
    """
    snap = pd.Timestamp(snapshot)
    end = snap + pd.Timedelta(days=horizon_days)
    past = tx[tx.txn_date <= snap]
    fut = tx[(tx.txn_date > snap) & (tx.txn_date <= end)]
    g = past.groupby("member_id")

    f = pd.DataFrame({"last_purchase": g.txn_date.max(), "first_purchase": g.txn_date.min(),
                      "n_purchases_total": g.size()})
    f["recency_days"] = (snap - f.last_purchase).dt.days

    age_days = (snap - past.txn_date).dt.days
    for d in (30, 90, 180, 365):
        f[f"freq_{d}"] = past[age_days <= d].groupby("member_id").size()
    p365 = past[age_days <= 365]
    f["spend_90"] = past[age_days <= 90].groupby("member_id").basket_value_ugx.sum()
    f["spend_365"] = p365.groupby("member_id").basket_value_ugx.sum()
    f["avg_basket_365"] = p365.groupby("member_id").basket_value_ugx.mean()
    f["avg_items_365"] = p365.groupby("member_id").items_count.mean()
    f["voucher_share_365"] = p365.assign(v=(p365.voucher_code != "NONE")).groupby("member_id").v.mean()
    f["active_months_12"] = p365.groupby("member_id").year_month.nunique()
    f["n_stores_365"] = p365.groupby("member_id").store_id.nunique()
    f["freq_prev90"] = past[(age_days > 90) & (age_days <= 180)].groupby("member_id").size()

    it = items[items.txn_date <= snap]
    it365 = it[(snap - it.txn_date).dt.days <= 365]
    f["n_categories_365"] = it365.groupby("member_id").category.nunique()

    gaps = past.groupby("member_id").txn_date.diff().dt.days
    f["median_gap_days"] = gaps.groupby(past.member_id).median()

    f = f.reset_index().rename(columns={"index": "member_id"})
    f = f.merge(members, on="member_id", how="inner")
    f = f[f.recency_days <= ACTIVE_LOOKBACK_DAYS].copy()          # active population

    # home-store loyalty
    home = p365.merge(members[["member_id", "home_store_id"]], on="member_id")
    f["home_store_share"] = f.member_id.map((home.store_id == home.home_store_id).groupby(home.member_id).mean())

    # fill the count/spend features that are legitimately zero
    zero = ["freq_30", "freq_90", "freq_180", "freq_365", "freq_prev90", "spend_90", "spend_365",
            "n_categories_365", "active_months_12", "n_stores_365"]
    f[zero] = f[zero].fillna(0)
    f["freq_trend"] = f.freq_90 - f.freq_prev90
    f["tenure_days"] = (snap - f.join_date).dt.days
    f["tenure_months"] = f.tenure_days / 30.44
    f["gap_ratio"] = f.recency_days / f.median_gap_days.clip(lower=7)
    f["has_gap"] = f.median_gap_days.notna()
    f["median_gap_filled"] = f.median_gap_days.fillna(f.median_gap_days.median())
    f["snapshot"] = snap

    # outcomes
    bought = set(fut.member_id)
    f["bought_in_window"] = f.member_id.isin(bought)
    f["churn_flat"] = (~f.bought_in_window).astype(int)
    silent = f.recency_days + horizon_days
    f["churn_relative"] = ((~f.bought_in_window) & (silent > 2 * f.median_gap_filled.clip(lower=30))).astype(int)
    return f


def tenure_band(months):
    bins = [-0.01, 3, 6, 12, 24, 48, 1000]
    labels = ["0-3 m", "4-6 m", "7-12 m", "13-24 m", "25-48 m", "49+ m"]
    return pd.cut(months, bins=bins, labels=labels)
