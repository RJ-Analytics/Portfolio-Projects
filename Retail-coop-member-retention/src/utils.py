"""Small helpers shared by the pipeline scripts."""
import re
import pandas as pd

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_mixed_date(s: pd.Series) -> pd.Series:
    """Parse text dates that arrive in three formats.

    * ISO         2019-03-07
    * UK/UG       07/03/2019   (day first - confirmed by values such as 23/01/2024)
    * Day-Mon-Yr  07-Mar-2019
    Anything else (blank, garbage) becomes NaT.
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


def clean_name(x):
    """Trim, collapse spaces, flip 'Surname, First' and apply Title Case."""
    if pd.isna(x):
        return x
    x = re.sub(r"\s+", " ", str(x)).strip()
    if "," in x:
        last, first = [p.strip() for p in x.split(",", 1)]
        x = f"{first} {last}"
    return x.title()


def normalise_phone(x):
    """Return +256XXXXXXXXX or NA. Handles 0XXXXXXXXX, 256 XXX XXX XXX, +256..., bare 9 digits."""
    if pd.isna(x) or str(x).strip() == "":
        return pd.NA
    d = re.sub(r"\D", "", str(x))
    if d.startswith("256"):
        d = d[3:]
    elif d.startswith("0"):
        d = d[1:]
    return f"+256{d}" if len(d) == 9 else pd.NA
