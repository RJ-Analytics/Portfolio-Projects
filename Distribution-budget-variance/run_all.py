"""Run the whole pipeline: raw exports -> clean tables -> variance analysis -> Excel model -> Power BI + SQL exports.

    python run_all.py

Takes under a minute. Outputs: data/processed/, reports/, excel/variance_model.xlsx, powerbi/exports/, data/sql_ready/.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
STEPS = ["01_clean_gl.py", "02_clean_budget.py", "03_clean_operations.py", "04_build_pnl.py", "05_variance_analysis.py",
         "06_rolling_forecast.py", "07_build_excel_model.py", "08_export_for_powerbi.py", "09_export_sql_ready.py"]
env = {**os.environ, "PYTHONPATH": str(SRC)}

for s in STEPS:
    print(f"\n{'=' * 8} {s} {'=' * 8}")
    t = time.time()
    r = subprocess.run([sys.executable, s], cwd=SRC, env=env)
    if r.returncode != 0:
        sys.exit(f"{s} failed (exit {r.returncode}); fix it before continuing")
    print(f"-- {s} finished in {time.time() - t:.1f}s")

# The workbook is written with formulas only. LibreOffice (if installed) calculates them so the file opens with values
# cached; Excel recalculates by itself on open, so this step is optional.
soffice = shutil.which("soffice") or shutil.which("libreoffice")
xlsx = ROOT / "excel" / "variance_model.xlsx"
if soffice:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", tmp, str(xlsx)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        out = Path(tmp) / xlsx.name
        if out.exists():
            shutil.copy(out, xlsx)
            print("\nExcel formulas recalculated with LibreOffice.")
else:
    print("\nLibreOffice not found: open excel/variance_model.xlsx in Excel and it will calculate on load.")

print("\nDone. Optional check of the SQL logic:  python tests/validate_sql_on_sqlite.py")
