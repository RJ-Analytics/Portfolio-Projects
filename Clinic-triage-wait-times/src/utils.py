import re
import numpy as np
import pandas as pd


def parse_dates(s: pd.Series) -> pd.Series:
    """dd/mm/yyyy (old register), yyyy-mm-dd (new register), d-Mon-yyyy. Explicit patterns only: never guess day/month."""
    s = s.astype("string").str.strip(); out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    for pat, fmt in ((r"^\d{2}/\d{2}/\d{4}$", "%d/%m/%Y"), (r"^\d{4}-\d{2}-\d{2}$", "%Y-%m-%d"), (r"^\d{1,2}-[A-Za-z]{3}-\d{4}$", "%d-%b-%Y"), (r"^\d{1,2} [A-Za-z]{3} \d{4}$", "%d %b %Y")):
        m = s.str.match(pat, na=False); out[m] = pd.to_datetime(s[m], format=fmt, errors="coerce")
    return out


def parse_minutes(s: pd.Series) -> pd.Series:
    """'08:42' or '8:42 AM' / '2:51 PM' -> minutes since midnight; blank -> NaN."""
    t = s.astype("string").str.strip(); out = pd.Series(np.nan, index=t.index)
    m24 = t.str.match(r"^\d{1,2}:\d{2}$", na=False)
    h = t[m24].str.split(":").str[0].astype(int); mi = t[m24].str.split(":").str[1].astype(int); out[m24] = h * 60 + mi
    m12 = t.str.match(r"^\d{1,2}:\d{2} ?[AaPp][Mm]$", na=False)
    parts = t[m12].str.extract(r"^(\d{1,2}):(\d{2}) ?([AaPp])[Mm]$"); h = parts[0].astype(int) % 12 + 12 * (parts[2].str.upper() == "P"); out[m12] = h * 60 + parts[1].astype(int)
    return out


class Log:
    def __init__(self): self.rows = []
    def note(self, step, detail, n): self.rows.append({"step": step, "detail": detail, "count": int(n)}); print(f"[{step}] {detail}: {int(n):,}")
    def save(self, p): pd.DataFrame(self.rows).to_csv(p, index=False)
