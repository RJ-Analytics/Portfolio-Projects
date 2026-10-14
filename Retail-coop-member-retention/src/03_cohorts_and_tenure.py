"""Step 3 - answer the business question with tenure, cohort and survival views.

Q: marketing spent the retention budget on long-tenured members. Was that the right group?

Outputs (tables -> reports/tables, tableau/exports; figures -> reports/figures)
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import SNAPSHOT, DATA_END, FIGURES, TABLEAU, ROOT, POLICY_DATE
from features import load_inputs, build_features, tenure_band
import plot_style as ps

ps.setup()
TABLES = ROOT / "reports" / "tables"
members, tx, items = load_inputs()
OBS_END = pd.Timestamp(DATA_END)

# ---------------------------------------------------------------- A. tenure bands
f = build_features(members, tx, items, SNAPSHOT)
f["tenure_band"] = tenure_band(f.tenure_months)
churners = f.churn_relative.sum()
band = (f.groupby("tenure_band", observed=True)
          .agg(active_members=("member_id", "size"), spend_365=("spend_365", "sum"),
               churn_rate=("churn_relative", "mean"), churn_rate_flat=("churn_flat", "mean"), churners=("churn_relative", "sum"),
               avg_spend_365=("spend_365", "mean"))
          .reset_index())
band["share_of_members"] = band.active_members / band.active_members.sum()
band["share_of_spend"] = band.spend_365 / band.spend_365.sum()
band["share_of_churners"] = band.churners / churners
band["spend_at_risk"] = f.assign(r=f.spend_365 * f.churn_relative).groupby("tenure_band", observed=True).r.sum().values
band.to_csv(TABLES / "tenure_band_summary.csv", index=False)
print(band.round(3).to_string(index=False))

fig, ax = plt.subplots(1, 2, figsize=(13, 4.2))
ax[0].bar(band.tenure_band.astype(str), band.churn_rate * 100, color=ps.PALETTE["primary"])
ax[0].axhline(f.churn_relative.mean() * 100, color=ps.PALETTE["accent"], ls="--", label="All active members")
ax[0].set(title="Churn rate by tenure band", ylabel="% churned (member-relative definition), Oct-Dec 2025", xlabel="Tenure at 30 Sep 2025")
ax[0].legend()
w = 0.38; x = np.arange(len(band))
ax[1].bar(x - w / 2, band.share_of_members * 100, w, label="% of members", color=ps.PALETTE["light"])
ax[1].bar(x + w / 2, band.share_of_churners * 100, w, label="% of churners", color=ps.PALETTE["accent"])
ax[1].set_xticks(x, band.tenure_band.astype(str))
ax[1].set(title="Where the churners actually are", ylabel="%", xlabel="Tenure at 30 Sep 2025")
ax[1].legend()
fig.savefig(FIGURES / "01_tenure_band_churn.png"); plt.close(fig)

# ---------------------------------------------------------------- B. cohort retention
# Only members who joined inside the till window, so their whole history is observed.
mem = members[(members.join_date >= "2023-01-01") & (members.join_date <= DATA_END)].copy()
mem["cohort"] = mem.join_date.dt.to_period("M")
t = tx.merge(mem[["member_id", "join_date", "cohort"]], on="member_id")
t["k"] = ((t.txn_date.dt.year - t.join_date.dt.year) * 12 + (t.txn_date.dt.month - t.join_date.dt.month))
t = t[t.k >= 0]
act = t.groupby(["cohort", "k"]).member_id.nunique().reset_index(name="active")
size = mem.groupby("cohort").size().rename("cohort_size")
act = act.merge(size, on="cohort")
last_full = pd.Period(OBS_END, "M") - 1                  # drop the last month (partial for late joiners)
act["cohort_age_max"] = (last_full - act.cohort).apply(lambda d: d.n)
act = act[act.k <= act.cohort_age_max]
act["retention"] = act.active / act.cohort_size
act["cohort"] = act.cohort.astype(str)
act.to_csv(TABLEAU / "cohort_retention.csv", index=False)
piv = act.pivot(index="cohort", columns="k", values="retention")

fig, ax = plt.subplots(figsize=(11, 6.5))
im = ax.imshow(piv.values * 100, aspect="auto", cmap="YlGnBu", vmin=20, vmax=100)
ax.set_xticks(range(0, piv.shape[1], 3), range(0, piv.shape[1], 3))
ax.set_yticks(range(0, piv.shape[0], 3), piv.index[::3])
ax.set(title="Share of each join-month cohort that buys in month k after joining",
       xlabel="Months since joining", ylabel="Join month"); ax.grid(False)
fig.colorbar(im, label="% of cohort active")
fig.savefig(FIGURES / "02_cohort_retention_heatmap.png"); plt.close(fig)

avg = act[act.k.between(0, 12)].groupby("k").apply(lambda d: d.active.sum() / d.cohort_size.sum(), include_groups=False)
avg.rename("avg_retention").to_csv(TABLES / "cohort_avg_retention_by_month.csv")
print("\nAverage cohort retention by month since join:\n", (avg.round(3) * 100).to_dict())

# ---------------------------------------------------------------- C. silence rate by tenure month
# Of members who bought in tenure month k, what % buy NOTHING in the next 3 months?
tm = t.groupby(["member_id", "k"]).size().reset_index()[["member_id", "k"]]
tm["key"] = list(zip(tm.member_id, tm.k))
have = set(tm.key)
join_m = mem.set_index("member_id").join_date.dt.to_period("M")
tm["join_m"] = tm.member_id.map(join_m)
tm = tm[(tm.join_m + tm.k + 3) <= last_full]               # next 3 months fully observed
tm["silent_next3"] = [not any((m, k + j) in have for j in (1, 2, 3)) for m, k in zip(tm.member_id, tm.k)]
haz = tm[tm.k <= 24].groupby("k").silent_next3.agg(["mean", "size"]).reset_index()
haz.columns = ["tenure_month", "silence_rate_next3m", "members"]
haz.to_csv(TABLEAU / "tenure_silence_rate.csv", index=False)
early = haz[haz.tenure_month <= 2].silence_rate_next3m.mean()
later = haz[haz.tenure_month.between(6, 24)].silence_rate_next3m.mean()
print(f"\nSilence-next-3-months, tenure months 0-2: {early:.1%} vs months 6-24: {later:.1%}  ({early/later:.1f}x)")

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(haz.tenure_month, haz.silence_rate_next3m * 100, marker="o", color=ps.PALETTE["primary"])
ax.axvspan(-0.5, 2.5, color=ps.PALETTE["accent"], alpha=0.12, label="First 3 months")
ax.set(title="Risk of going silent is highest in a member's first months",
       xlabel="Tenure month (0 = month of joining)", ylabel="% with no purchase in the next 3 months")
ax.legend(); fig.savefig(FIGURES / "03_tenure_silence_rate.png"); plt.close(fig)

# ---------------------------------------------------------------- D. Kaplan-Meier: time to first 90-day silence
def km(durations, events):
    d = pd.DataFrame({"t": durations, "e": events}).sort_values("t")
    surv, s = [], 1.0
    at_risk = len(d)
    out = []
    for tt, g in d.groupby("t"):
        deaths = g.e.sum()
        if at_risk > 0 and deaths:
            s *= 1 - deaths / at_risk
        out.append((tt, s))
        at_risk -= len(g)
    return pd.DataFrame(out, columns=["day", "survival"])

dates = tx.groupby("member_id").txn_date.apply(lambda s: np.sort(s.unique()))
rows = []
for mid, jd in mem.set_index("member_id").join_date.items():
    if jd > OBS_END - pd.Timedelta(days=90):
        continue                                  # not enough follow-up to see a 90-day silence
    d = dates.get(mid, np.array([], dtype="datetime64[ns]"))
    pts = np.concatenate([[np.datetime64(jd)], d[d >= np.datetime64(jd)], [np.datetime64(OBS_END)]])
    gaps = np.diff(pts).astype("timedelta64[D]").astype(int)
    idx = np.where(gaps > 90)[0]
    if len(idx):
        rows.append((mid, (pts[idx[0]] - pts[0]).astype("timedelta64[D]").astype(int), 1))
    else:
        rows.append((mid, (OBS_END - jd).days - 90, 0))
surv = pd.DataFrame(rows, columns=["member_id", "t", "event"]).merge(mem[["member_id", "join_channel", "membership_tier"]])
surv["t"] = surv.t.clip(lower=0)
curve = km(surv.t, surv.event)
curve.to_csv(TABLES / "km_time_to_first_90d_silence.csv", index=False)
p = {d: float(curve[curve.day <= d].survival.iloc[-1]) for d in (30, 90, 180, 365)}
print("\nKM survival (no 90-day silence yet):", {k: round(v, 3) for k, v in p.items()})

# "One-and-done": no purchase in days 1-90 after the join date (join day itself excluded)
def no_repeat_90(jd, mid):
    d = dates.get(mid, np.array([], dtype="datetime64[ns]"))
    lo, hi = np.datetime64(jd + pd.Timedelta(days=1)), np.datetime64(jd + pd.Timedelta(days=90))
    return not ((d >= lo) & (d <= hi)).any()

ob = mem[mem.join_date <= OBS_END - pd.Timedelta(days=90)].copy()
ob["no_repeat_90"] = [no_repeat_90(jd, mid) for mid, jd in zip(ob.member_id, ob.join_date)]
onboard = ob.groupby("join_channel").no_repeat_90.agg(["mean", "size"]).reset_index()
onboard.loc[len(onboard)] = ["All joiners", ob.no_repeat_90.mean(), len(ob)]
onboard.to_csv(TABLES / "onboarding_no_repeat_90d.csv", index=False)
print("\nShare with no purchase in days 1-90 after joining:\n", onboard.round(3).to_string(index=False))

# Convert the survival curve into an average MONTHLY hazard per tenure window
S = lambda d: float(curve[curve.day <= d].survival.iloc[-1])
windows = [(0, 30), (30, 90), (90, 180), (180, 365)]
hz = pd.DataFrame([{"window_days": f"{a}-{b}", "monthly_hazard": 1 - (S(b) / S(a)) ** (30 / (b - a))} for a, b in windows])
hz["relative_to_180_365"] = hz.monthly_hazard / hz.monthly_hazard.iloc[-1]
hz.to_csv(TABLES / "km_monthly_hazard.csv", index=False)
print("\nKM average monthly hazard of a first 90-day silence:\n", hz.round(3).to_string(index=False))

fig, ax = plt.subplots(figsize=(8, 4))
for ch, c in [("Referral", ps.PALETTE["good"]), ("Online", ps.PALETTE["bad"]), ("In-store", ps.PALETTE["primary"])]:
    s = surv[surv.join_channel == ch]
    cv = km(s.t, s.event)
    ax.step(cv.day, cv.survival * 100, where="post", label=f"{ch} (n={len(s):,})", color=c)
ax.set(title="Time until a member first goes silent for 90+ days", xlabel="Days since joining",
       ylabel="% of members not yet silent", ylim=(0, 100), xlim=(0, 700))
ax.legend(); fig.savefig(FIGURES / "04_km_by_channel.png"); plt.close(fig)

# ---------------------------------------------------------------- E. welcome-offer change (3 Mar 2025)
pol = pd.Timestamp(POLICY_DATE)
def went_quiet_91_180(jd, mid):
    d = dates.get(mid, np.array([], dtype="datetime64[ns]"))
    lo, hi = np.datetime64(jd + pd.Timedelta(days=91)), np.datetime64(jd + pd.Timedelta(days=180))
    return not ((d >= lo) & (d <= hi)).any()

w = mem[(mem.join_date + pd.Timedelta(days=180)) <= OBS_END].copy()   # full 180 days observed
w["quiet_91_180"] = [went_quiet_91_180(jd, mid) for mid, jd in zip(w.member_id, w.join_date)]
post = w[w.join_date >= pol]
pre_yoy = w[(w.join_date >= pol - pd.DateOffset(years=1)) & (w.join_date < pol - pd.DateOffset(years=1) + (post.join_date.max() - pol) + pd.Timedelta(days=1))]
pre_prev = w[(w.join_date >= pol - pd.Timedelta(days=(post.join_date.max() - pol).days + 1)) & (w.join_date < pol)]

def ztest(a, b):
    p1, p2, n1, n2 = a.mean(), b.mean(), len(a), len(b)
    p = (a.sum() + b.sum()) / (n1 + n2)
    z = (p1 - p2) / np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    from math import erf, sqrt
    pval = 2 * (1 - 0.5 * (1 + erf(abs(z) / sqrt(2))))
    se = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return p1, p2, p1 - p2, (p1 - p2 - 1.96 * se, p1 - p2 + 1.96 * se), z, pval

rows = []
for label, ref in [("Same months of 2024 (seasonal match)", pre_yoy), ("Equal-length window just before 3 Mar 2025", pre_prev),
                   ("All joiners before 3 Mar 2025 (with 180d follow-up)", w[w.join_date < pol])]:
    p1, p2, diff, ci, z, pv = ztest(post.quiet_91_180.astype(int), ref.quiet_91_180.astype(int))
    rows.append({"comparison": label, "post_n": len(post), "post_quiet_rate": p1, "ref_n": len(ref), "ref_quiet_rate": p2,
                 "diff_pp": diff * 100, "ci_low_pp": ci[0] * 100, "ci_high_pp": ci[1] * 100, "p_value": pv})
welcome = pd.DataFrame(rows)
welcome.to_csv(TABLES / "welcome_offer_test.csv", index=False)
print("\nWelcome offer change - share going quiet in days 91-180:\n", welcome.round(4).to_string(index=False))

# ---------------------------------------------------------------- F. segment cuts of churn (snapshot)
cuts = []
for col in ["membership_tier", "join_channel", "home_store_id", "gender"]:
    d = f.groupby(col, observed=True).agg(members=("member_id", "size"), churn_rate=("churn_relative", "mean")).reset_index()
    d.insert(0, "dimension", col); d = d.rename(columns={col: "value"}); cuts.append(d)
pd.concat(cuts).to_csv(TABLES / "churn_by_segment.csv", index=False)
print("\n", pd.concat(cuts).round(3).to_string(index=False))
