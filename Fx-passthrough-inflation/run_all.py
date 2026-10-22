"""Run the whole pipeline: raw files -> clean quarterly dataset -> R models -> Excel workbook -> checks.

    python run_all.py

Needs Python (requirements.txt) and R with sandwich, lmtest, tseries, ggplot2 (r/packages.txt). Without R the baseline coefficient tables are
written from Python so the Excel step still runs, but the robustness tables and figures 03-06 need R.
"""
import os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent; SRC = ROOT / "src"
env = {**os.environ, "PYTHONPATH": str(SRC)}


def run(cmd, cwd, label):
    print(f"\n{'=' * 8} {label} {'=' * 8}"); t = time.time()
    r = subprocess.run(cmd, cwd=cwd, env=env)
    if r.returncode != 0: sys.exit(f"{label} failed (exit {r.returncode})")
    print(f"-- {label} finished in {time.time() - t:.1f}s")


for s in ["01_clean_fx.py", "02_clean_cpi.py", "03_clean_other_series.py", "04_build_dataset.py", "05_stationarity.py"]:
    run([sys.executable, s], SRC, s)

rscript = shutil.which("Rscript")
if rscript:
    for s in ["r/01_distributed_lag.R", "r/02_robustness.R"]:
        run([rscript, s], ROOT, s)
else:
    print("\nRscript not found: writing the baseline tables from Python instead (no robustness tables or R figures).")
    run([sys.executable, "model_python.py", "--write"], SRC, "model_python.py --write")
    if not (ROOT / "reports" / "tables" / "robustness.csv").exists():
        sys.exit("reports/tables/robustness.csv is missing: install R and rerun, or use the committed copy from the repository.")

run([sys.executable, "06_build_excel_workbook.py"], SRC, "06_build_excel_workbook.py")
soffice = shutil.which("soffice") or shutil.which("libreoffice")
xlsx = ROOT / "excel" / "passthrough_workbook.xlsx"
if soffice:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", tmp, str(xlsx)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        if (Path(tmp) / xlsx.name).exists(): shutil.copy(Path(tmp) / xlsx.name, xlsx); print("\nWorkbook formulas recalculated with LibreOffice.")
else:
    print("\nLibreOffice not found: Excel will calculate the workbook when you open it.")
if rscript:
    run([sys.executable, "tests/check_python_vs_r.py"], ROOT, "tests/check_python_vs_r.py")
print("\nDone.")
