"""Run the whole pipeline end to end:  python run_all.py

Order matters - each step reads the previous step's output from data/processed/.
"""
import os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = ["01_clean_members.py", "02_clean_transactions.py", "03_cohorts_and_tenure.py", "04_rfm_segmentation.py",
         "05_churn_model.py", "06_export_for_tableau.py", "07_export_sql_ready.py"]
env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}

for step in STEPS:
    t0 = time.time()
    print(f"\n{'=' * 78}\n>> {step}\n{'=' * 78}", flush=True)
    subprocess.run([sys.executable, str(ROOT / "src" / step)], check=True, env=env, cwd=ROOT)
    print(f"-- {step} finished in {time.time() - t0:.0f}s", flush=True)

print("\nOptional: python tests/validate_sql_on_sqlite.py   (cross-checks sql/*.sql against pandas)")
