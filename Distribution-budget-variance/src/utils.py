"""Small helpers shared by the pipeline scripts."""
import re
import numpy as np
import pandas as pd

from config import DEPOT_NAME_TO_ID


def parse_mixed_date(s: pd.Series) -> pd.Series:
    """Parse text dates that arrive in three formats.

    * ISO         2024-03-07
    * UK/UG       07/03/2024   (day first)
    * Day-Mon-Yr  07-Mar-2024
    Anything else becomes NaT.
    """
    s = s.astype("string").str.strip()
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    iso = s.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)
    slash = s.str.match(r"^\d{2}/\d{2}/\d{4}$", na=False)
    mon = s.str.match(r"^\d{1,2}-[A-Za-z]{3}-\d{4}$", na=False)
    out[iso] = pd.to_datetime(s[iso], format="%Y-%m-%d", errors="coerce")
    out[slash] = pd.to_datetime(s[slash], format="%d/%m/%Y", errors="coerce")
    out[mon] = pd.to_datetime(s[mon], format="%d-%b-%Y", errors="coerce")
    return out


def to_number(s: pd.Series) -> pd.Series:
    """'1,250,000' -> 1250000 ; '(450,000)' -> -450000 ; '' -> NaN ; '2,398 km' -> 2398."""
    t = s.astype("string").str.strip()
    neg = t.str.match(r"^\(.*\)$", na=False)
    t = t.str.replace(r"[^\d.\-]", "", regex=True).replace("", pd.NA)
    v = pd.to_numeric(t, errors="coerce")
    v[neg.fillna(False)] = -v[neg.fillna(False)].abs()
    return v.astype(float)


def account_digits(s: pd.Series) -> pd.Series:
    """'6-200', ' 6-200', '6200 ' -> 6200 (int)."""
    return pd.to_numeric(s.astype("string").str.replace(r"\D", "", regex=True), errors="coerce").astype("Int64")


def depot_id(s: pd.Series) -> pd.Series:
    """Map branch names in any case / spacing to KLA, JIN, MBR, GUL; blank stays NA."""
    t = s.astype("string").str.strip().str.lower()
    out = t.map(DEPOT_NAME_TO_ID)
    out[(t.isna()) | (t == "")] = pd.NA
    return out


def clean_text(s: pd.Series) -> pd.Series:
    """Trim, collapse spaces; shouting (ALL CAPS) becomes sentence case."""
    t = s.astype("string").str.replace(r"\s+", " ", regex=True).str.strip()
    shout = t.str.upper().eq(t) & t.str.contains(r"[A-Z]", na=False)
    t = t.where(~shout, t.str.lower().str.capitalize())
    return t


def quarter_label(period: pd.Series) -> pd.Series:
    """'2025-08' -> '2025 Q3'."""
    p = pd.PeriodIndex(period, freq="M")
    return pd.Series([f"{x.year} Q{x.quarter}" for x in p], index=period.index)


def ugx_m(x, d=1):
    """UGX -> millions, rounded."""
    return np.round(np.asarray(x, dtype=float) / 1e6, d)
