"""Step 4 - RFM segmentation as of 31 Dec 2025 (trailing 12 months) + CRM-status audit."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import DATA_END, PROCESSED, TABLEAU, FIGURES, ROOT
from features import load_inputs
import plot_style as ps

ps.setup()
TABLES = ROOT / "reports" / "tables"
members, tx, items = load_inputs()
asof = pd.Timestamp(DATA_END)

# ---- raw R, F, M over the last 365 days ------------------------------------
last12 = tx[(tx.txn_date > asof - pd.Timedelta(days=365)) & (tx.txn_date <= asof)]
allg = tx.groupby("member_id").txn_date.max()
rfm = pd.DataFrame({"recency_days": (asof - allg).dt.days})
rfm["frequency_12m"] = last12.groupby("member_id").size()
rfm["monetary_12m"] = last12.groupby("member_id").basket_value_ugx.sum()
rfm[["frequency_12m", "monetary_12m"]] = rfm[["frequency_12m", "monetary_12m"]].fillna(0)
rfm = rfm.reset_index()


def quintile(s, ascending=True):
    """Score 1-5 using rank(method='first') so heavy ties do not collapse the bins."""
    r = s.rank(method="first", ascending=ascending)
    return pd.qcut(r, 5, labels=[1, 2, 3, 4, 5]).astype(int)


# Score only members who bought in the last 12 months; the rest are handled explicitly.
act = rfm[rfm.frequency_12m > 0].copy()
act["R"] = quintile(act.recency_days, ascending=False)     # smaller recency = higher score
act["F"] = quintile(act.frequency_12m)
act["M"] = quintile(act.monetary_12m)
act["rfm_score"] = act.R.astype(str) + act.F.astype(str) + act.M.astype(str)
rfm = rfm.merge(act[["member_id", "R", "F", "M", "rfm_score"]], on="member_id", how="left")

full = members.merge(rfm, on="member_id", how="left")
full["tenure_days"] = (asof - full.join_date).dt.days


def segment(r):
    if pd.isna(r.R):
        return "Lapsed (no purchase in 12m)" if not pd.isna(r.recency_days) else "Never purchased (2023-25)"
    R, F, M = r.R, r.F, r.M
    if R >= 4 and F >= 4: return "Champions"
    if R <= 2 and F >= 4 and M >= 4: return "Can't lose them"
    if R <= 2 and F >= 3: return "At risk"
    if R >= 3 and F >= 3: return "Loyal"
    if r.tenure_days <= 90: return "New members"
    if R >= 3: return "Promising"
    if R == 2: return "About to sleep"
    return "Hibernating"


full["segment"] = full.apply(segment, axis=1)

# ---- recency status vs the hand-maintained CRM flag --------------------------
def recency_status(d):
    if pd.isna(d): return "Never purchased"
    return "Bought <=90d" if d <= 90 else ("Quiet 91-180d" if d <= 180 else "Quiet >180d")

full["recency_status"] = full.recency_days.map(recency_status)
audit = pd.crosstab(full.crm_status_raw, full.recency_status, margins=True)
audit.to_csv(TABLES / "crm_status_vs_recency.csv")
print("Recency status share:\n", (full.recency_status.value_counts(normalize=True) * 100).round(1).to_dict())
print("\nCRM 'Active' members by recency status:\n",
      (full[full.crm_status_raw == "Active"].recency_status.value_counts(normalize=True) * 100).round(1).to_dict())
rep = (full.recency_days <= 90).mean()
two = (last12.assign(d=(asof - last12.txn_date).dt.days).query("d <= 90").groupby("member_id").size() >= 2).sum() / len(full)
print(f"\nMembers with 2+ purchases in last 90 days: {two:.1%}")

# ---- segment summary ----------------------------------------------------------
seg = (full.groupby("segment")
       .agg(members=("member_id", "size"), spend_12m=("monetary_12m", "sum"),
            avg_recency_days=("recency_days", "mean"), avg_frequency=("frequency_12m", "mean"),
            avg_spend=("monetary_12m", "mean"))
       .reset_index())
seg["share_of_members"] = seg.members / seg.members.sum()
seg["share_of_spend"] = seg.spend_12m / seg.spend_12m.sum()
order = ["Champions", "Loyal", "Promising", "New members", "About to sleep", "At risk", "Can't lose them",
         "Hibernating", "Lapsed (no purchase in 12m)", "Never purchased (2023-25)"]
seg["o"] = seg.segment.map({s: i for i, s in enumerate(order)})
seg = seg.sort_values("o").drop(columns="o")
seg.to_csv(TABLEAU / "rfm_segment_summary.csv", index=False)
seg.to_csv(TABLES / "rfm_segment_summary.csv", index=False)
print("\n", seg.round(3).to_string(index=False))

full.to_csv(PROCESSED / "rfm_members.csv", index=False)

fig, ax = plt.subplots(figsize=(10, 4.6))
x = np.arange(len(seg)); w = 0.4
ax.bar(x - w / 2, seg.share_of_members * 100, w, label="% of members", color=ps.PALETTE["light"])
ax.bar(x + w / 2, seg.share_of_spend * 100, w, label="% of 12-month spend", color=ps.PALETTE["primary"])
ax.set_xticks(x, [s.replace(" (", "\n(") for s in seg.segment], rotation=35, ha="right")
ax.set(title="RFM segments: share of members vs share of spend (12 months to 31 Dec 2025)", ylabel="%")
ax.legend(); fig.savefig(FIGURES / "05_rfm_segments.png"); plt.close(fig)
