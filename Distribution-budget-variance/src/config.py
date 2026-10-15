"""Shared paths and analysis constants for the distribution budget-variance project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
SQL_READY = ROOT / "data" / "sql_ready"
FIGURES = ROOT / "reports" / "figures"
TABLES = ROOT / "reports" / "tables"
REPORTS = ROOT / "reports"
POWERBI = ROOT / "powerbi" / "exports"
EXCEL = ROOT / "excel"

for p in (PROCESSED, SQL_READY, FIGURES, TABLES, POWERBI, EXCEL):
    p.mkdir(parents=True, exist_ok=True)

# --- Reporting basis ----------------------------------------------------------
FISCAL_YEARS = (2024, 2025)          # fiscal year = calendar year
FOCUS_YEAR = 2025                    # the year the case study reports on
DEPOTS = ["KLA", "JIN", "MBR", "GUL"]
DEPOT_NAME_TO_ID = {"kampala": "KLA", "kampala hq": "KLA", "kla": "KLA", "jinja": "JIN", "jin": "JIN",
                    "mbarara": "MBR", "mbr": "MBR", "gulu": "GUL", "gul": "GUL"}
CATEGORIES = {"BEV": "Beverages", "FDS": "Packaged Foods", "HHC": "Household Care",
              "PCR": "Personal Care", "STA": "Stationery & Other"}

# --- Cleaning rules -----------------------------------------------------------
BALANCE_TOLERANCE = 1                # UGX; journals out by more than this are exceptions
SUSPENSE_ACCOUNT = 6999
# Retired account -> budget line (decision documented in docs/02_cleaning_decisions.md)
RETIRED_ACCOUNT_RULES = {6330: "TRVL"}
# Keyword rules used to reclassify suspense postings from the narration (first match wins)
SUSPENSE_KEYWORDS = [
    (r"fuel|diesel", "FUEL"),
    (r"tyre|spares|garage|servicing|truck repair", "REP"),
    (r"airtime|data bundle|internet", "TEL"),
    (r"electricity|water bill", "UTIL"),
    (r"bank charge", "BANK"),
    (r"travel|subsistence|entertainment", "TRVL"),
    (r"stationery|sundry", "SUND"),
]
UNALLOCATED_DEFAULT_LINE = "SUND"    # suspense items with no usable keyword stay in opex, flagged
CITY_TO_DEPOT = {"kampala": "KLA", "jinja": "JIN", "mbarara": "MBR", "gulu": "GUL"}
# Accounts that are only ever booked centrally (used when a depot is blank and the narration has no city)
HQ_ONLY_LINES = {"PROF", "BANK", "IT", "LIC"}

# --- Variance and exception rules ---------------------------------------------
EXCEPTION_MIN_ABS_UGX = 1_000_000    # a line-depot-month is an exception if |variance| >= UGX 1.0m ...
EXCEPTION_MIN_PCT = 0.10             # ... and |variance| >= 10% of its budget
RECON_TOLERANCE = 0.005              # GL vs sales-system revenue: flag depot-months more than 0.5% apart
RANDOM_STATE = 42
