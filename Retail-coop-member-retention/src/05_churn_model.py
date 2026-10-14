"""Step 5 - churn model with a time-based split.

Target  : churn_flat = no purchase in the 92 days after the snapshot (members active in the prior 180 days)
Features: built strictly as of each snapshot (src/features.py)
Split   : train on earlier quarterly snapshots, validate on 30 Jun 2025, TEST ONCE on 30 Sep 2025
          (outcome window Oct-Dec 2025) - no random shuffling across time.
"""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, roc_curve
from sklearn.calibration import calibration_curve
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from config import PROCESSED, TABLEAU, FIGURES, ROOT, RANDOM_STATE
from features import load_inputs, build_features, tenure_band
import plot_style as ps

ps.setup()
TABLES = ROOT / "reports" / "tables"
members, tx, items = load_inputs()

SNAPS_TRAIN = ["2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31"]
SNAP_VALID, SNAP_TEST = "2025-06-30", "2025-09-30"
TARGET = "churn_flat"

NUM = ["recency_days", "freq_30", "freq_90", "freq_180", "freq_365", "freq_trend", "spend_365",
       "avg_basket_365", "avg_items_365", "voucher_share_365", "active_months_12", "n_stores_365",
       "n_categories_365", "median_gap_filled", "gap_ratio", "home_store_share", "tenure_months",
       "age_at_2025_end", "household_size"]
BIN = ["has_gap", "has_valid_phone", "has_valid_email"]
CAT = ["membership_tier", "join_channel", "gender", "home_store_id", "marketing_opt_in_txt"]


def make(snapshot):
    d = build_features(members, tx, items, snapshot)
    d["marketing_opt_in_txt"] = d.marketing_opt_in.map({True: "opt_in", False: "opt_out"}).fillna("unknown")
    d["avg_basket_365"] = np.log1p(d.avg_basket_365)       # skewed -> log
    d["spend_365"] = np.log1p(d.spend_365)
    for c in BIN:
        d[c] = d[c].astype(int)
    return d


def preprocessor(scale):
    num = Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True))] +
                   ([("sc", StandardScaler())] if scale else []))
    return ColumnTransformer([("num", num, NUM + BIN),
                              ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20), CAT)])


def lr(C):
    return Pipeline([("pre", preprocessor(True)), ("m", LogisticRegression(C=C, max_iter=2000))])


def gb(depth, iters):
    return Pipeline([("pre", preprocessor(False)),
                     ("m", HistGradientBoostingClassifier(max_depth=depth, max_iter=iters, learning_rate=0.05,
                                                          l2_regularization=1.0, random_state=RANDOM_STATE))])


train = pd.concat([make(s) for s in SNAPS_TRAIN]); valid = make(SNAP_VALID); test = make(SNAP_TEST)
X = lambda d: d[NUM + BIN + CAT]
print(f"train {len(train):,} rows ({TARGET} rate {train[TARGET].mean():.3f}) | valid {len(valid):,} "
      f"({valid[TARGET].mean():.3f}) | test {len(test):,} ({test[TARGET].mean():.3f})")

# --------------------------------------------------------------- light tuning on the validation snapshot
cands = {**{f"LogReg C={c}": lr(c) for c in (0.01, 0.1, 1.0)},
         **{f"GradBoost depth={d} iters={i}": gb(d, i) for d in (2, 3, 4) for i in (150, 300)}}
val_rows = []
for name, mdl in cands.items():
    mdl.fit(X(train), train[TARGET])
    val_rows.append({"model": name, "valid_auc": roc_auc_score(valid[TARGET], mdl.predict_proba(X(valid))[:, 1])})
val = pd.DataFrame(val_rows).sort_values("valid_auc", ascending=False)
val.to_csv(TABLES / "model_validation.csv", index=False)
print("\nValidation (30 Jun 2025 snapshot):\n", val.round(4).to_string(index=False))
best_lr = max([n for n in cands if n.startswith("LogReg")], key=lambda n: val.set_index("model").valid_auc[n])
best_gb = max([n for n in cands if n.startswith("Grad")], key=lambda n: val.set_index("model").valid_auc[n])

# --------------------------------------------------------------- refit on train+valid, test once
full = pd.concat([train, valid])
final = {"Logistic regression": cands[best_lr], "Gradient boosting": cands[best_gb]}
for m_ in final.values():
    m_.fit(X(full), full[TARGET])
base = test[TARGET].mean()
res, probs = [], {}
for name, m_ in final.items():
    p = m_.predict_proba(X(test))[:, 1]; probs[name] = p
    order = np.argsort(-p); y = test[TARGET].values[order]
    res.append({"model": name, "test_auc": roc_auc_score(test[TARGET], p),
                "pr_auc": average_precision_score(test[TARGET], p), "brier": brier_score_loss(test[TARGET], p),
                "auc_vs_relative_label": roc_auc_score(test.churn_relative, p),
                "top10pct_capture": y[:int(.1 * len(y))].sum() / y.sum(),
                "top20pct_capture": y[:int(.2 * len(y))].sum() / y.sum(),
                "top10pct_lift": y[:int(.1 * len(y))].mean() / base})
res = pd.DataFrame(res); res["chosen_params"] = [best_lr, best_gb]
res["baseline_churn_rate"] = base
res.to_csv(TABLES / "model_test_results.csv", index=False)
print("\nTEST (30 Sep 2025 snapshot, outcome Oct-Dec 2025):\n", res.round(3).drop(columns="chosen_params").to_string(index=False))
print("Chosen:", best_lr, "|", best_gb)

# --- naive baselines for context
print("\nBaselines on test: recency only AUC =", round(roc_auc_score(test[TARGET], test.recency_days), 3),
      "| tenure only AUC =", round(roc_auc_score(test[TARGET], -test.tenure_months), 3))

# --------------------------------------------------------------- figures
fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
for name, p in probs.items():
    fpr, tpr, _ = roc_curve(test[TARGET], p)
    ax[0].plot(fpr, tpr, label=f"{name} (AUC {roc_auc_score(test[TARGET], p):.3f})")
    fr, mp = calibration_curve(test[TARGET], p, n_bins=10, strategy="quantile")
    ax[1].plot(mp, fr, marker="o", label=name)
ax[0].plot([0, 1], [0, 1], "--", color=ps.PALETTE["grey"]); ax[0].set(title="ROC (test snapshot)", xlabel="False positive rate", ylabel="True positive rate"); ax[0].legend()
ax[1].plot([0, 1], [0, 1], "--", color=ps.PALETTE["grey"]); ax[1].set(title="Calibration (test snapshot)", xlabel="Predicted churn probability", ylabel="Observed churn rate"); ax[1].legend()
best_name = res.sort_values("test_auc", ascending=False).iloc[0].model
dec = test.assign(p=probs[best_name]); dec["decile"] = pd.qcut(dec.p.rank(method="first"), 10, labels=range(1, 11)).astype(int)      # 10 = highest predicted risk
dtab = dec.groupby("decile").agg(members=("member_id", "size"), predicted=("p", "mean"), observed=(TARGET, "mean")).reset_index().sort_values("decile")
dtab["lift"] = dtab.observed / base
dtab.to_csv(TABLES / "decile_lift_table.csv", index=False)
ax[2].bar(dtab.decile.astype(str), dtab.observed * 100, color=ps.PALETTE["primary"]); ax[2].axhline(base * 100, color=ps.PALETTE["accent"], ls="--", label="Average")
ax[2].set(title="Observed churn by predicted-risk decile", xlabel="Risk decile (10 = highest predicted risk)", ylabel="% churned"); ax[2].legend()
fig.savefig(FIGURES / "06_model_evaluation.png"); plt.close(fig)
print("\nDecile table:\n", dtab.round(3).to_string(index=False))

# --------------------------------------------------------------- explain: LR coefficients + permutation importance
lrm = final["Logistic regression"]
names = lrm.named_steps["pre"].get_feature_names_out()
coef = pd.DataFrame({"feature": [n.split("__", 1)[1] for n in names], "coef_per_sd": lrm.named_steps["m"].coef_[0]})
coef["odds_ratio_per_sd"] = np.exp(coef.coef_per_sd)
coef = coef[~coef.feature.str.startswith("missingindicator")].sort_values("coef_per_sd", key=abs, ascending=False)
coef.to_csv(TABLES / "logreg_coefficients.csv", index=False)
print("\nTop logistic coefficients (per 1 SD for numeric features):\n", coef.head(14).round(3).to_string(index=False))

samp = test.sample(min(4000, len(test)), random_state=RANDOM_STATE)
pi = permutation_importance(final["Gradient boosting"], X(samp), samp[TARGET], scoring="roc_auc", n_repeats=5, random_state=RANDOM_STATE)
imp = pd.DataFrame({"feature": NUM + BIN + CAT, "auc_drop": pi.importances_mean}).sort_values("auc_drop", ascending=False)
imp.to_csv(TABLES / "gb_permutation_importance.csv", index=False)
print("\nTop permutation importances (GB):\n", imp.head(10).round(4).to_string(index=False))
fig, ax = plt.subplots(figsize=(7, 4.5)); t_ = imp.head(10).iloc[::-1]
ax.barh(t_.feature, t_.auc_drop, color=ps.PALETTE["primary"]); ax.set(title="What drives churn risk (permutation importance)", xlabel="Drop in AUC when the feature is shuffled")
fig.savefig(FIGURES / "07_feature_importance.png"); plt.close(fig)

# --------------------------------------------------------------- business test: who should retention target?
test2 = test.assign(p=probs[best_name], spend_raw=np.expm1(test.spend_365), tband=tenure_band(test.tenure_months))
n_budget = int(0.2 * len(test2))                                   # same budget: contact 20% of active members
pol_tenure = test2[test2.tenure_months >= 25].sample(n_budget, random_state=RANDOM_STATE)   # "long-tenured" policy
pol_model = test2.nlargest(n_budget, "p")
pol_rand = test2.sample(n_budget, random_state=RANDOM_STATE)
pol_value = test2.assign(ev=test2.p * test2.spend_raw).nlargest(n_budget, "ev")     # expected spend at risk
rows = []
for nm, d in [("Long-tenured members (25+ months), random pick", pol_tenure), ("Random 20% of active members", pol_rand), (f"Top 20% by model risk ({best_name})", pol_model),
                ("Top 20% by risk x spend (expected value at risk)", pol_value)]:
    rows.append({"policy": nm, "members_contacted": len(d), "churners_reached": int(d[TARGET].sum()),
                 "share_of_all_churners": d[TARGET].sum() / test2[TARGET].sum(),
                 "churner_spend_reached_ugx": float((d.spend_raw * d[TARGET]).sum()),
                 "share_of_churner_spend": float((d.spend_raw * d[TARGET]).sum() / (test2.spend_raw * test2[TARGET]).sum())})
pol = pd.DataFrame(rows); pol.to_csv(TABLES / "targeting_policy_comparison.csv", index=False)
print("\nTargeting policy comparison (same contact budget):\n", pol.round(3).to_string(index=False))

# --------------------------------------------------------------- score everyone active at 31 Dec 2025 for the dashboard
all_train = pd.concat([train, valid, test])
prod = cands[best_gb]                      # best gradient-boosting config, refit on every labelled snapshot
prod.fit(X(all_train), all_train[TARGET])
now = make("2025-12-31")
now["churn_risk_92d"] = prod.predict_proba(X(now))[:, 1]
now["risk_band"] = pd.cut(now.churn_risk_92d, [0, .15, .30, .50, 1], labels=["Low", "Medium", "High", "Very high"], include_lowest=True)
now[["member_id", "churn_risk_92d", "risk_band"]].to_csv(PROCESSED / "churn_scores_2025_12_31.csv", index=False)
print("\nScored", len(now), "active members at 31 Dec 2025; risk bands:", now.risk_band.value_counts().to_dict())

summary = {"test_auc_logreg": float(res.iloc[0].test_auc), "test_auc_gb": float(res.iloc[1].test_auc),
           "baseline_churn_rate_test": float(base), "n_test": int(len(test)), "best_model_name": best_name}
(ROOT / "reports" / "model_summary.json").write_text(json.dumps(summary, indent=2))
