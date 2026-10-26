"""Run the whole pipeline: raw register -> clean visits -> weekly table -> R bootstrap and adjustment -> figures -> checks.

    python run_all.py        (needs Python packages in requirements.txt and R with the packages in r/packages.txt; about a minute)
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent; SRC = ROOT / "src"; env = {**os.environ, "PYTHONPATH": str(SRC)}
rscript = shutil.which("Rscript")
if not rscript: sys.exit("Rscript not found. Install R and the packages in r/packages.txt, then run again.")


def run(cmd, cwd, label):
    print(f"\n{'=' * 8} {label} {'=' * 8}"); t = time.time()
    if subprocess.run(cmd, cwd=cwd, env=env).returncode: sys.exit(f"{label} failed")
    print(f"-- {label} finished in {time.time() - t:.1f}s")


for s in ["01_clean_register.py", "02_build_weekly.py", "03_export_sql_ready.py"]: run([sys.executable, s], SRC, s)
for s in ["01_weekly_bootstrap.R", "02_before_after.R", "03_triage_effect.R", "04_figures.R"]: run([rscript, f"r/{s}"], ROOT, f"r/{s}")
run([sys.executable, "tests/check_python_vs_r.py"], ROOT, "tests/check_python_vs_r.py")
run([sys.executable, "tests/validate_sql_on_sqlite.py"], ROOT, "tests/validate_sql_on_sqlite.py")
print("\nDone.")
