"""Helpers shared by the cleaning scripts."""
import re
import numpy as np
import pandas as pd


def parse_dates(s: pd.Series) -> pd.Series:
    """Daily dates in two layouts: 02-Jan-2019, 2022/01/03, plus ISO and dd/mm/yyyy for safety. Never guess day/month order."""
    s = s.astype("string").str.strip()
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    for pat, fmt in ((r"^\d{1,2}-[A-Za-z]{3}-\d{4}$", "%d-%b-%Y"), (r"^\d{4}/\d{2}/\d{2}$", "%Y/%m/%d"),
                     (r"^\d{4}-\d{2}-\d{2}$", "%Y-%m-%d"), (r"^\d{2}/\d{2}/\d{4}$", "%d/%m/%Y"), (r"^\d{1,2} [A-Za-z]{3} \d{4}$", "%d %b %Y")):
        m = s.str.match(pat, na=False)
        out[m] = pd.to_datetime(s[m], format=fmt, errors="coerce")
    return out


def parse_months(s: pd.Series) -> pd.PeriodIndex:
    """Monthly labels: Oct-17, 2017-10, October 2017, Oct 2017 -> Period('2017-10', 'M')."""
    s = s.astype("string").str.strip()
    out = []
    for v in s:
        if re.match(r"^\d{4}-\d{2}$", v): out.append(pd.Period(v, "M"))
        elif re.match(r"^[A-Za-z]{3}-\d{2}$", v): out.append(pd.Period(pd.to_datetime(v, format="%b-%y"), "M"))
        elif re.match(r"^[A-Za-z]{3} \d{4}$", v): out.append(pd.Period(pd.to_datetime(v, format="%b %Y"), "M"))
        elif re.match(r"^[A-Za-z]+ \d{4}$", v): out.append(pd.Period(pd.to_datetime(v, format="%B %Y"), "M"))
        else: raise ValueError(f"unrecognised month label: {v!r}")
    return pd.PeriodIndex(out, freq="M")


def to_number(s: pd.Series) -> pd.Series:
    """'3,712.45' -> 3712.45 ; 'n/a', '..', '-', '' -> NaN."""
    t = s.astype("string").str.strip().str.replace(",", "", regex=False)
    t = t.where(~t.isin(["n/a", "N/A", "..", "-", "", "NA"]), pd.NA)
    return pd.to_numeric(t, errors="coerce").astype(float)


def fiscal_to_calendar(label: str) -> pd.Period:
    """Uganda's fiscal year runs July-June. FY2018/19 Q1 = Jul-Sep 2018 = calendar 2018Q3.
    Accepts 'FY2018/19 Q1', '2018/19 Q1' and 'Q1 FY18/19'."""
    m = re.match(r"^FY(\d{4})/(\d{2}) Q([1-4])$", label) or re.match(r"^(\d{4})/(\d{2}) Q([1-4])$", label)
    if m:
        y0, fq = int(m.group(1)), int(m.group(3))
    else:
        m = re.match(r"^Q([1-4]) FY(\d{2})/(\d{2})$", label)
        if not m: raise ValueError(f"unrecognised fiscal quarter: {label!r}")
        fq, y0 = int(m.group(1)), 2000 + int(m.group(2))
    cal_q = {1: 3, 2: 4, 3: 1, 4: 2}[fq]
    year = y0 if fq <= 2 else y0 + 1
    return pd.Period(f"{year}Q{cal_q}", "Q")


class Log:
    def __init__(self): self.rows = []
    def note(self, step, detail, n):
        self.rows.append({"step": step, "detail": detail, "count": int(n)}); print(f"[{step}] {detail}: {int(n):,}")
    def save(self, path): pd.DataFrame(self.rows).to_csv(path, index=False)
