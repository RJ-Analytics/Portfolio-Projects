"""Shared paths and analysis constants for the retail co-op retention project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"
TABLEAU = ROOT / "tableau" / "exports"

for p in (PROCESSED, FIGURES, TABLEAU):
    p.mkdir(parents=True, exist_ok=True)

# --- Analysis window (till data covers 1 Jan 2023 - 31 Dec 2025) -------------
DATA_START = "2023-01-01"
DATA_END = "2025-12-31"

# --- Churn model: features built as of SNAPSHOT, outcome observed after it ----
SNAPSHOT = "2025-09-30"
OUTCOME_END = "2025-12-31"           # Oct-Dec 2025 is the outcome window
ACTIVE_LOOKBACK_DAYS = 180           # modelling population: bought in last 180 days

# --- Welcome-offer policy change (month 6 voucher -> week 2 SMS) -------------
POLICY_DATE = "2025-03-03"

# --- Stores trade 08:00-21:00, so anything outside is a suspect timestamp ----
TRADING_OPEN_HOUR = 8
TRADING_CLOSE_HOUR = 21

RANDOM_STATE = 42
