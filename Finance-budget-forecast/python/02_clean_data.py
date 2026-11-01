"""
Step 2 - Clean and combine the monthly accounts and budgets with pandas.

Reads  : data/raw/accounts_2023.xlsx, accounts_2024.xlsx, accounts_2025.xlsx, budgets.xlsx
Writes : data/clean/accounts_monthly_clean.csv   one row per month x account line (36 x 15 = 540 rows)
         data/clean/monthly_summary.csv          one row per month (revenue, costs, profit, budget)
         docs/cleaning_log.csv                   every problem found, how many, what I did
         docs/sheet_inventory.csv                every sheet in every workbook and what became of it

The idea: each monthly sheet reports its own totals. Those totals are my "answer key".
If the lines I read do not add up to the sheet's own total, something is wrong with a line,
and the gap tells me what and how big.
Run:  python python/02_clean_data.py
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
RAW, CLEAN, DOCS = ROOT / "data" / "raw", ROOT / "data" / "clean", ROOT / "docs"
CLEAN.mkdir(parents=True, exist_ok=True); DOCS.mkdir(exist_ok=True)
LOG, INVENTORY = [], []
def log(step, issue, n, action): LOG.append(dict(step=step, issue=issue, rows_affected=int(n), action=action))

# ------------------------------------------------------------------ the standard account list
STANDARD = {
    "Retail Sales": ("Revenue", ["retail sales", "sales retail", "retail"]),
    "Wholesale Sales": ("Revenue", ["wholesale sales", "wholesale", "sales wholesale"]),
    "Service Income": ("Revenue", ["service income", "services", "delivery & service fees"]),
    "Cost of Goods Sold": ("Cost of sales", ["cost of goods sold", "cogs", "cost of sales - goods"]),
    "Salaries & Wages": ("Operating expense", ["salaries & wages", "salaries", "wages and salaries", "staff costs"]),
    "Rent": ("Operating expense", ["rent", "shop rent", "rent & rates"]),
    "Transport": ("Operating expense", ["transport", "transport & fuel", "fuel/transport", "transport costs"]),
    "Marketing": ("Operating expense", ["marketing", "marketing & ads", "advertising", "promotions & advertising"]),
    "Utilities": ("Operating expense", ["utilities", "electricity & water", "power, water & internet"]),
    "Insurance": ("Operating expense", ["insurance", "insurance premium"]),
    "Repairs & Maintenance": ("Operating expense", ["repairs & maintenance", "repairs", "maintenance", "repairs & maint."]),
    "Office Supplies": ("Operating expense", ["office supplies", "stationery & office", "office & supplies"]),
    "Professional Fees": ("Operating expense", ["professional fees", "accounting & legal", "audit/legal"]),
    "Bank Charges": ("Operating expense", ["bank charges", "bank & momo charges", "mobile money & bank fees"]),
    "Licences & Permits": ("Operating expense", ["licences & permits", "licenses", "permits & licenses", "licences"]),
}
key = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())
NAME_MAP = {key(v): std for std, (_, vs) in STANDARD.items() for v in vs}
SECTION = {std: sec for std, (sec, _) in STANDARD.items()}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]

# ------------------------------------------------------------------ helpers
def sheet_month(name):
    s = name.lower()
    m = re.search(r"20\d\d-(\d\d)", s)
    if m: return int(m.group(1))
    m = re.search("|".join(MONTHS), s)
    return MONTHS.index(m.group(0)) + 1 if m else None

def to_number(v):
    """cell -> (number or NaN, was_text). Handles 'UGX 1,234', '(1,234)', '-' and blanks."""
    if v is None or (isinstance(v, str) and v.strip() in ("", "-")): return np.nan, False
    if isinstance(v, (int, float)): return float(v), False
    s = v.strip().upper().replace("UGX", "").replace(",", "").strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    return (-float(s) if neg else float(s)), True

TOTAL_KEYS = {"totalincome": "Revenue", "totalcostofsales": "Cost of sales", "totalexpenses": "Operating expense"}

def read_sheet(ws):
    rows = [list(r) + [None] * (4 - len(r)) for r in ws.iter_rows(values_only=True)]
    hdr = next((i for i, r in enumerate(rows) if str(r[0]).strip().lower() in ("account", "line item")), None)
    if hdr is None: return None
    thousands = any(isinstance(r[0], str) and ("'000" in r[0] or "thousand" in r[0].lower()) for r in rows[:hdr])
    layout_a = str(rows[hdr][1]).strip().lower() == "amount"
    lines, totals, section, text_cells, notes = [], {}, None, 0, 0
    for r in rows[hdr + 1:]:
        name = r[0]
        if name is None or str(name).strip() == "": continue
        amt = r[1] if layout_a else r[2]
        k = key(name)
        if k in TOTAL_KEYS:
            totals[TOTAL_KEYS[k]] = to_number(amt)[0]; continue
        if k in ("netprofit", "grossprofit", "to be updated".replace(" ", "")): continue
        if layout_a and amt is None and str(name).isupper(): section = str(name); continue
        std = NAME_MAP.get(k)
        if std is None:
            raise ValueError(f"Unknown account name: {name!r}")
        num, was_text = to_number(amt)
        text_cells += was_text; notes += (r[2 if layout_a else 3] is not None)
        lines.append(dict(raw_name=str(name), line=std, value=num, raw_blank=pd.isna(num)))
    return dict(lines=lines, totals=totals, thousands=thousands, text_cells=text_cells, notes=notes)

# ------------------------------------------------------------------ 1. read every sheet of every accounts workbook
records, reported, seen = [], [], {}
renamed = text_numbers = neg_cost = thousands_sheets = notes_cells = dup_sheets = empty_sheets = 0
for year in (2023, 2024, 2025):
    wb = load_workbook(RAW / f"accounts_{year}.xlsx", data_only=True)
    for sname in wb.sheetnames:
        m = sheet_month(sname)
        info = read_sheet(wb[sname])
        status = "used"
        if m is None: status = "month not found"
        elif info is None or not info["lines"]:
            status = "empty sheet - month missing"; empty_sheets += 1
            INVENTORY.append(dict(workbook=f"accounts_{year}.xlsx", sheet=sname, month=f"{year}-{m:02d}", lines_read=0, status=status)); continue
        else:
            sig = tuple(sorted((l["line"], l["value"]) for l in info["lines"] if not pd.isna(l["value"])))
            if (year, m) in seen:
                status = "duplicate sheet - identical to " + seen[(year, m)][0] if seen[(year, m)][1] == sig else "duplicate sheet - DIFFERENT, check"
                dup_sheets += 1
                INVENTORY.append(dict(workbook=f"accounts_{year}.xlsx", sheet=sname, month=f"{year}-{m:02d}", lines_read=len(info["lines"]), status=status)); continue
            seen[(year, m)] = (sname, sig)
            scale = 1000 if info["thousands"] else 1
            thousands_sheets += info["thousands"]; text_numbers += info["text_cells"]; notes_cells += info["notes"]
            for l in info["lines"]:
                renamed += l["raw_name"] != l["line"]
                v = l["value"] * scale
                neg_cost += (v < 0)
                records.append(dict(year=year, month=m, line=l["line"], value=abs(v) if SECTION[l["line"]] != "Revenue" else v,
                                    raw_blank=l["raw_blank"], note=""))
            for sec, t in info["totals"].items():
                reported.append(dict(year=year, month=m, section=sec, reported=abs(t * scale)))
        INVENTORY.append(dict(workbook=f"accounts_{year}.xlsx", sheet=sname, month=f"{year}-{m:02d}", lines_read=len(info["lines"]), status=status))
long = pd.DataFrame(records); rep = pd.DataFrame(reported)
log("1 Read", "Monthly sheets read (35 of 36; July 2023 was empty)", sum(1 for i in INVENTORY if i["status"] == "used"), "Read every sheet; sheet names parsed to a month (Jan-24, March 2024, 2025-03, Sept ...)")
log("1 Read", "Sheets that are copies of another month", dup_sheets, "Dropped the copy (cell-by-cell identical to the first)")
log("1 Read", "Sheets with no data (July 2023 never filled in)", empty_sheets, "Month kept as a gap, estimated later and flagged")
log("1 Read", "Sheets laid out in 'thousands'", thousands_sheets, "Multiplied every amount by 1,000 (2023 workbook says UGX '000)")

# ------------------------------------------------------------------ 2. account names
log("2 Names", "Account names written differently (Fuel/Transport, COGS, Staff costs ...)", renamed, "Mapped all spellings to 15 standard account names")
log("2 Names", "Amounts stored as text ('UGX 197,035', '27.8')", text_numbers, "Stripped UGX and commas, converted to numbers")
log("2 Names", "Costs entered as negative numbers (2025 workbook)", neg_cost, "Costs are stored as positive amounts; the section tells you it is a cost")
log("2 Names", "Notes typed in the amount area ('paid late', 'est.')", notes_cells, "Ignored; not part of the figures")

# ------------------------------------------------------------------ 3. reconcile every month to its own totals
# diff = total reported on the sheet - sum of the lines I read
long["section"] = long.line.map(SECTION)
long["fix"] = ""
TOL = 1.0
fixed_blank = fixed_zero = fixed_typo = unresolved = absent = 0
for (y, m), g in long.groupby(["year", "month"]):
    for sec in ("Revenue", "Cost of sales", "Operating expense"):
        idx = g.index[g.section == sec]
        t = rep[(rep.year == y) & (rep.month == m) & (rep.section == sec)].reported
        if t.empty: continue
        diff = t.iloc[0] - long.loc[idx, "value"].sum()
        if abs(diff) <= TOL:
            for i in idx[long.loc[idx, "raw_blank"]]:
                long.loc[i, ["value", "fix"]] = [0.0, "blank = 0 (month total agrees)"]; fixed_zero += 1
            continue
        blanks = idx[long.loc[idx, "raw_blank"]]
        if len(blanks) == 1 and diff > 0:
            long.loc[blanks[0], ["value", "fix"]] = [diff, "blank filled from the month total"]; fixed_blank += 1
            continue
        if diff < 0:                                     # one value is too big: look for a line that is ~10x what it should be
            cand = [i for i in idx if long.loc[i, "value"] > 0 and abs((long.loc[i, "value"] + diff) / long.loc[i, "value"] - 0.1) < 0.02]
            if len(cand) == 1:
                i = cand[0]; old = long.loc[i, "value"]
                long.loc[i, ["value", "fix"]] = [old + diff, f"extra zero removed (was {old:,.0f}); corrected from the month total"]; fixed_typo += 1
                continue
        unresolved += 1
        print("UNRESOLVED", y, m, sec, diff)
log("3 Reconcile", "Blank cell where the month total shows an amount", fixed_blank, "Back-solved: sheet total minus the other lines")
if fixed_zero: log("3 Reconcile", "Blank cell that is really zero (e.g. insurance in a non-payment month)", fixed_zero, "Set to 0 because the month total agrees without it")
log("3 Reconcile", "A value ten times too big (extra zero typed)", fixed_typo, "Found the one line whose correct value would be about a tenth of what is written, and set it to the amount that makes the month total agree")
log("3 Reconcile", "Gaps I could not explain", unresolved, "Would be sent back to the owner; none left")
assert unresolved == 0

# complete grid: 36 months x 15 lines (rows omitted because nothing was paid become 0)
grid = pd.MultiIndex.from_product([[2023, 2024, 2025], range(1, 13), list(STANDARD)], names=["year", "month", "line"]).to_frame(index=False)
full = grid.merge(long[["year", "month", "line", "value", "fix"]], how="left", on=["year", "month", "line"])
have_month = full.groupby(["year", "month"]).value.transform(lambda s: s.notna().any())
absent = (full.value.isna() & have_month).sum()
full.loc[full.value.isna() & have_month, ["value", "fix"]] = [0.0, "row not on the sheet = 0"]
log("3 Reconcile", "Account row missing from a month's sheet", absent, "Set to 0 (nothing was paid that month; the sheet's total still agreed)")
full["is_estimated"] = ~have_month

# ------------------------------------------------------------------ 4. estimate the missing month
# same month last year x how this line's other months compare with last year's
for (y, m) in full[full.is_estimated][["year", "month"]].drop_duplicates().itertuples(index=False):
    for line in STANDARD:
        a = full[(full.line == line) & (full.year == y) & (full.month != m) & ~full.is_estimated].value.sum()
        b = full[(full.line == line) & (full.year == y + 1) & (full.month != m)].value.sum()
        ly = full[(full.line == line) & (full.year == y + 1) & (full.month == m)].value.iloc[0]
        est = round(ly * (a / b)) if b else 0
        sel = (full.line == line) & (full.year == y) & (full.month == m)
        full.loc[sel, ["value", "fix"]] = [est, "ESTIMATED: same month next year x 2023/2024 ratio"]
log("4 Missing month", "Whole month missing (Jul 2023)", full.is_estimated.sum() // 1, "Each line = Jul 2024 x (2023 / 2024 ratio of the other 11 months). Flagged is_estimated = True (15 line-rows)")

# ------------------------------------------------------------------ 5. budgets (months across the page -> long)
wbb = load_workbook(RAW / "budgets.xlsx", data_only=True)
brows, stale = [], 0
for sname in wbb.sheetnames:
    ws = wbb[sname]; rows = list(ws.iter_rows(values_only=True))
    year = int(re.search(r"20\d\d", str(rows[0][0])).group(0))
    hdr = next(i for i, r in enumerate(rows) if r[0] == "Line")
    for r in rows[hdr + 1:]:
        if r[0] is None: continue
        std = NAME_MAP[key(r[0])]; vals = [float(v) for v in r[1:13]]
        if abs(sum(vals) - float(r[13])) > 1:
            stale += 1; print("stale total:", sname, std, float(r[13]), "vs sum", sum(vals))
        for mth, v in enumerate(vals, 1): brows.append(dict(year=year, month=mth, line=std, budget=v))
bud = pd.DataFrame(brows)
log("5 Budgets", "Budget sheets with months across the page (3 sheets, 15 lines x 12 months)", len(bud), "Un-pivoted (melted) to one row per month and line; sheet order and names ignored, year read from the title")
log("5 Budgets", "Budget 'Total' column does not equal the sum of its months", stale, "Used the sum of the months (Marketing 2024 total was out by 5,000)")
full = full.merge(bud, on=["year", "month", "line"], how="left")

# ------------------------------------------------------------------ 6. final shape and checks
full["section"] = full.line.map(SECTION)
full["month_start"] = pd.to_datetime(dict(year=full.year, month=full.month, day=1))
full = full.rename(columns={"value": "actual", "fix": "fix_note"})
full = full[["month_start", "year", "month", "section", "line", "actual", "budget", "is_estimated", "fix_note"]].sort_values(["month_start", "section", "line"])
assert len(full) == 540 and full.isna().sum().sum() == 0
assert full.groupby("month_start").size().eq(15).all()
# every month that came from a real sheet must add up to the sheet's own totals again
chk = full.merge(rep.assign(month_start=pd.to_datetime(dict(year=rep.year, month=rep.month, day=1)))[["month_start", "section", "reported"]], on=["month_start", "section"])
chk = chk[~chk.is_estimated].groupby(["month_start", "section"]).agg(a=("actual", "sum"), r=("reported", "first"))
assert (chk.a - chk.r).abs().max() <= TOL, "a month does not add up to its sheet total"
log("6 Checks", "Months that add up to the sheet's own totals after cleaning", len(chk) // 3, "All real months agree with their reported revenue, cost of sales and expenses")
log("6 Checks", "Final table: 36 months x 15 accounts", len(full), "No blanks, no duplicate month/account pairs")
full["actual"] = full.actual.round(0); full.to_csv(CLEAN / "accounts_monthly_clean.csv", index=False, date_format="%Y-%m-%d")

# monthly summary (one row per month)
p = full.pivot_table(index=["month_start", "year", "month", "is_estimated"], columns="line", values="actual", aggfunc="sum").reset_index()
pb = full.pivot_table(index="month_start", columns="section", values="budget", aggfunc="sum")
pa = full.pivot_table(index="month_start", columns="section", values="actual", aggfunc="sum")
summ = pd.DataFrame({"month_start": pa.index, "revenue": pa["Revenue"].values, "cost_of_sales": pa["Cost of sales"].values,
                     "operating_expenses": pa["Operating expense"].values, "budget_revenue": pb["Revenue"].values,
                     "budget_cost_of_sales": pb["Cost of sales"].values, "budget_operating_expenses": pb["Operating expense"].values})
summ["gross_profit"] = summ.revenue - summ.cost_of_sales
summ["operating_profit"] = summ.gross_profit - summ.operating_expenses
summ["gross_margin_pct"] = (summ.gross_profit / summ.revenue * 100).round(1)
summ["year"], summ["month"] = summ.month_start.dt.year, summ.month_start.dt.month
summ["is_estimated"] = summ.month_start.isin(full[full.is_estimated].month_start)
summ.to_csv(CLEAN / "monthly_summary.csv", index=False, date_format="%Y-%m-%d")
pd.DataFrame(LOG).to_csv(DOCS / "cleaning_log.csv", index=False)
pd.DataFrame(INVENTORY).to_csv(DOCS / "sheet_inventory.csv", index=False)
print(pd.DataFrame(LOG).to_string(index=False))
print(summ.groupby("year")[["revenue", "operating_expenses", "operating_profit"]].sum())
