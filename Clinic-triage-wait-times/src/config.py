"""Shared paths and constants for the clinic triage wait-time project."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
RAW, PROCESSED = ROOT / "data" / "raw", ROOT / "data" / "processed"
SQL_READY = ROOT / "data" / "sql_ready"
FIGURES, TABLES, REPORTS, TABLEAU = ROOT / "reports" / "figures", ROOT / "reports" / "tables", ROOT / "reports", ROOT / "tableau"
for p in (PROCESSED, SQL_READY, FIGURES, TABLES, TABLEAU): p.mkdir(parents=True, exist_ok=True)

STUDY_START = "2025-02-03"          # Monday of week 1
STUDY_END = "2025-11-01"
CHANGE_DATE = "2025-06-09"          # new triage rule (Monday of week 19), confirmed by clinic_changes_log.csv
CLOSE_TIME_MIN = 17 * 60 + 30       # clinic stops starting consultations at 17:30
MAX_PLAUSIBLE_WAIT = 480            # minutes; anything longer than 8 hours is an error, not a wait
SWAP_LIMIT = 360                    # a negative wait within 6 hours is a swapped arrival/seen pair
BOOTSTRAP_B = 2000
