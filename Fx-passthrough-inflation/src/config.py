"""Shared paths and constants for the exchange-rate pass-through project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"
TABLES = ROOT / "reports" / "tables"
REPORTS = ROOT / "reports"
EXCEL = ROOT / "excel"
for p in (PROCESSED, FIGURES, TABLES, EXCEL):
    p.mkdir(parents=True, exist_ok=True)

# --- sample ---------------------------------------------------------------------------------------------
FIRST_QUARTER = "2017Q4"      # raw series start here so that lags are available for the first estimation quarter
SAMPLE_START = "2019Q1"       # first quarter in the estimation sample (28 quarters to 2025Q4)
SAMPLE_END = "2025Q4"
N_LAGS = 4                    # exchange-rate lags 0..4 (a year of lags)
NW_LAGS = 3                   # Newey-West truncation, floor(4*(n/100)^(2/9)) for n = 28
COVID_QUARTERS = ["2020Q2", "2020Q3"]

# --- cleaning rules -------------------------------------------------------------------------------------------
FX_OUTLIER_RATIO = 3.0        # a daily rate more than 3x (or under 1/3 of) its 21-day rolling median is a keying error
FX_MIN_OBS_PER_QUARTER = 40   # a quarterly average needs at least this many daily observations
CPI_BASE_OVERLAP = ("2020-07", "2021-06")    # months where the old (2009/10) and new (2016/17) bases both exist
HP_LAMBDA = 1600              # quarterly Hodrick-Prescott smoothing parameter
