"""Cross-check: the R distributed-lag results (reports/tables/*.csv) must equal an independent Python (statsmodels) estimate.
Run after `python run_all.py`:   python tests/check_python_vs_r.py
"""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from model_python import fit_dl

T = Path(__file__).resolve().parents[1] / "reports" / "tables"
ok = []


def check(name, a, b, tol=1e-6):
    good = abs(a - b) <= tol; ok.append(good); print(("PASS " if good else "FAIL ") + f"{name}: python={a:.6f} R={b:.6f}")


tab, cum, n, _ = fit_dl()
r_tab, r_cum = pd.read_csv(T / "lag_coefficients.csv"), pd.read_csv(T / "cumulative_passthrough.csv")
for k in range(5):
    check(f"lag {k} coefficient", tab.coef[k], r_tab.coef[k]); check(f"lag {k} HAC se", tab.se[k], r_tab.se[k])
check("cumulative pass-through", cum.cumulative.iloc[-1], r_cum.cumulative.iloc[-1]); check("cumulative se", cum.se.iloc[-1], r_cum.se.iloc[-1])
check("cumulative CI low", cum.ci_lo.iloc[-1], r_cum.ci_lo.iloc[-1], 1e-5); check("cumulative CI high", cum.ci_hi.iloc[-1], r_cum.ci_hi.iloc[-1], 1e-5)
rob = pd.read_csv(T / "robustness.csv").set_index("spec")
t20, c20, n20, _ = fit_dl(drop_years=[2020]); check("excluding 2020: cumulative", c20.cumulative.iloc[-1], rob.loc["Exclude all of 2020", "cumulative"])
tc, cc, nc, _ = fit_dl(dep="dl_core"); check("core CPI: cumulative", cc.cumulative.iloc[-1], rob.loc["Core CPI as dependent variable", "cumulative"])
t2, c2, n2, _ = fit_dl(K=2); check("2 lags: cumulative", c2.cumulative.iloc[-1], rob.loc["2 lags", "cumulative"])
tn, cn, nn, _ = fit_dl(controls=[]); check("no controls: cumulative", cn.cumulative.iloc[-1], rob.loc["No controls", "cumulative"])
print(f"\n{sum(ok)}/{len(ok)} checks passed"); sys.exit(0 if all(ok) else 1)
