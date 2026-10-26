"""Cross-check the deterministic parts of the R analysis against an independent Python calculation.
(The bootstrap bands are random, so only point estimates and fitted relationships are compared.)
Run after `python run_all.py`:  python tests/check_python_vs_r.py
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, statsmodels.api as sm

R = Path(__file__).resolve().parents[1]; T = R / "reports" / "tables"; P = R / "data" / "processed"
ok = []
def check(name, a, b, tol=1e-6):
    good = abs(float(a) - float(b)) <= tol; ok.append(good); print(("PASS " if good else "FAIL ") + f"{name}: python={float(a):.5f} R={float(b):.5f}")

w = pd.read_csv(P / "weekly_metrics.csv"); v = pd.read_csv(P / "visits_clean.csv"); s = v[v.wait_min.notna()]
ci = pd.read_csv(T / "weekly_medians_ci.csv")
for typ, col in (("Booked", "median_booked"), ("Walk-in", "median_walkin"), ("All", "median_pooled")):
    r = ci[ci.arrival_type == typ].set_index("week")["median"]; check(f"weekly {typ} medians (max abs diff over 39 weeks)", (r - w.set_index("week")[col]).abs().max(), 0)
ba = pd.read_csv(T / "before_after_medians.csv").set_index("group")
for g, d in (("Booked", s[s.arrival_type == "Booked"]), ("Walk-in", s[s.arrival_type == "Walk-in"]), ("All", s)):
    check(f"{g} median before", d[d.week < 19].wait_min.median(), ba.loc[g, "median_before"]); check(f"{g} median after", d[d.week >= 19].wait_min.median(), ba.loc[g, "median_after"])
eff = pd.read_csv(T / "triage_effect.csv"); pre, post = w[w.week < 19], w[w.week >= 19]
for g, y in (("Booked", "median_booked"), ("Walk-in", "median_walkin")):
    m = sm.OLS(pre[y], sm.add_constant(pre.visits_per_doctor_day)).fit(); cf = m.predict(sm.add_constant(post.visits_per_doctor_day))
    r = eff[(eff.group == g) & eff.method.str.startswith("Load-adjusted")].effect_min.iloc[0]
    check(f"{g} load-adjusted effect", (post[y] - cf).mean(), r)
    m2 = sm.OLS(w[y], sm.add_constant(w[["visits_per_doctor_day", "post"]])).fit(); r2 = eff[(eff.group == g) & eff.method.str.startswith("Regression")].effect_min.iloc[0]
    check(f"{g} post coefficient in the all-weeks regression", m2.params["post"], r2)
lr = pd.read_csv(T / "load_response.csv").set_index("group"); m = sm.OLS(pre.median_booked, sm.add_constant(pre.visits_per_doctor_day)).fit()
check("booked load slope", m.params.iloc[1], lr.loc["Booked", "slope"]); check("booked load R-squared", m.rsquared, lr.loc["Booked", "r2"])
print(f"\n{sum(ok)}/{len(ok)} checks passed"); sys.exit(0 if all(ok) else 1)
