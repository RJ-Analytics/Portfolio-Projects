"""
Step 1 - Generate three years of messy monthly accounts for a small trading business.

Everything is invented. The business is "Nile View Traders", a Kampala shop that sells to
walk-in customers (retail), to other shops (wholesale) and charges delivery fees (services).

What it writes (like files an owner might hand to an analyst):
  data/raw/accounts_2023.xlsx   one sheet per month, layout A, amounts in thousands
  data/raw/accounts_2024.xlsx   one sheet per month, layout B
  data/raw/accounts_2025.xlsx   one sheet per month, layout B, costs entered as negatives
  data/raw/budgets.xlsx         one sheet per year, months across the page

Run:  python python/01_generate_data.py
Optional: --truth path.csv  saves the true monthly figures (to test the cleaning; a real analyst never has this)
"""
import argparse, calendar, random
from pathlib import Path
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font

SEED = 7
rng = np.random.default_rng(SEED); random.seed(SEED)
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"; RAW.mkdir(parents=True, exist_ok=True)
BUSINESS = "NILE VIEW TRADERS LTD"
MON = [calendar.month_abbr[i] for i in range(1, 13)]

# name, section, spellings people actually used
LINES = [
    ("Retail Sales", "Revenue", ["Retail sales", "Sales - Retail", "retail"]),
    ("Wholesale Sales", "Revenue", ["Wholesale", "Wholesale sales", "Sales - Wholesale"]),
    ("Service Income", "Revenue", ["Services", "Delivery & service fees", "Service income"]),
    ("Cost of Goods Sold", "Cost of sales", ["Cost of goods sold", "COGS", "Cost of sales - goods"]),
    ("Salaries & Wages", "Operating expense", ["Salaries", "Wages and salaries", "Staff costs"]),
    ("Rent", "Operating expense", ["Shop rent", "Rent & rates"]),
    ("Transport", "Operating expense", ["Transport & fuel", "Fuel/Transport", "Transport costs"]),
    ("Marketing", "Operating expense", ["Marketing & ads", "Advertising", "Promotions & advertising"]),
    ("Utilities", "Operating expense", ["Electricity & water", "Power, water & internet", "utilities"]),
    ("Insurance", "Operating expense", ["Insurance premium", "insurance"]),
    ("Repairs & Maintenance", "Operating expense", ["Repairs", "Maintenance", "Repairs & maint."]),
    ("Office Supplies", "Operating expense", ["Stationery & office", "Office & supplies"]),
    ("Professional Fees", "Operating expense", ["Accounting & legal", "Audit/legal", "Professional fees"]),
    ("Bank Charges", "Operating expense", ["Bank & MoMo charges", "Mobile money & bank fees", "bank charges"]),
    ("Licences & Permits", "Operating expense", ["Licenses", "Permits & licenses", "Licences"]),
]
NAMES = [l[0] for l in LINES]; SECTION = {l[0]: l[1] for l in LINES}; VARIANTS = {l[0]: l[2] for l in LINES}
OPEX = [n for n in NAMES if SECTION[n] == "Operating expense"]

# ------------------------------------------------------------------ the TRUE numbers
T = np.arange(36); YEAR = 2023 + T // 12; MONTH = T % 12 + 1
S = np.array([.93, .92, .97, .98, 1.0, 1.0, .98, 1.0, 1.03, 1.05, 1.08, 1.13]); S = S / S.mean()
trend = 326200 + 2500 * T
rev = trend * S[MONTH - 1] * (1 + rng.normal(0, 0.025, 36))
rev[YEAR == 2025] *= 4_800_000 / rev[YEAR == 2025].sum()                  # 2025 revenue = 4.8M
r_share = 0.60 - 0.0018 * T + rng.normal(0, .01, 36); w_share = 0.30 + 0.0018 * T + rng.normal(0, .01, 36)
revenue = {"Retail Sales": rev * r_share, "Wholesale Sales": rev * w_share, "Service Income": rev * (1 - r_share - w_share)}
cogs = rev * 0.545 * (1 + rng.normal(0, .012, 36))

rev_budget = trend * S[MONTH - 1] * 0.975
for y, tot in ((2023, rev[YEAR == 2023].sum() * .99), (2024, rev[YEAR == 2024].sum() * .985), (2025, 4_700_000)):
    rev_budget[YEAR == y] *= tot / rev_budget[YEAR == y].sum()
budget = {"Retail Sales": rev_budget * .59, "Wholesale Sales": rev_budget * .31, "Service Income": rev_budget * .10,
          "Cost of Goods Sold": rev_budget * 0.54}

ANNUAL25 = {"Salaries & Wages": 620000, "Rent": 240000, "Transport": 250000, "Marketing": 160000, "Utilities": 96000,
            "Insurance": 48000, "Repairs & Maintenance": 60000, "Office Supplies": 36000, "Professional Fees": 40000,
            "Bank Charges": 30000, "Licences & Permits": 20000}                                   # 1.6M
TARGET25 = {"Salaries & Wages": 1.13, "Rent": 0, "Transport": 6.2, "Marketing": 4.5, "Utilities": 1.4, "Insurance": 0,
            "Repairs & Maintenance": -3.0, "Office Supplies": 1.2, "Professional Fees": -3.0, "Bank Charges": 1.0,
            "Licences & Permits": 0}                                                               # total +1.8%
OVER_OTHER = {y: {n: rng.uniform(-3, 6) if n in ("Transport", "Marketing") else rng.uniform(-2, 2.5) for n in OPEX} for y in (2023, 2024)}
SD = {"Salaries & Wages": .004, "Rent": 0, "Transport": .06, "Marketing": .12, "Utilities": .05, "Insurance": 0,
      "Repairs & Maintenance": .35, "Office Supplies": .10, "Professional Fees": 0, "Bank Charges": .04, "Licences & Permits": 0}
MKT_W = np.array([.06, .06, .07, .07, .07, .07, .07, .08, .09, .10, .13, .13])
def weights(n):
    q = np.zeros(12)
    if n == "Marketing": return MKT_W
    if n in ("Transport", "Bank Charges"): return S / S.sum()
    if n == "Insurance": q[[0, 3, 6, 9]] = .25; return q
    if n == "Professional Fees": q[[2, 5, 8, 11]] = .25; return q
    if n == "Licences & Permits": q[0] = 1; return q
    return np.full(12, 1 / 12)

for n in OPEX:
    b, a = np.zeros(36), np.zeros(36)
    for y in (2023, 2024, 2025):
        sel = YEAR == y
        ann = ANNUAL25[n] / (1.07 ** (2025 - y))
        bm = np.round(ann * weights(n)); bm[np.argmax(bm)] += round(ann) - bm.sum()
        pct = TARGET25[n] if y == 2025 else OVER_OTHER[y][n]
        am = bm * (1 + pct / 100) * np.exp(rng.normal(0, SD[n], 12))
        if y == 2025 and am.sum() > 0: am *= bm.sum() * (1 + pct / 100) / am.sum()           # hit the 2025 target exactly
        b[sel], a[sel] = bm, am
    budget[n] = b; revenue[n] = a
actual = {**{k: v for k, v in revenue.items() if k in NAMES}, "Cost of Goods Sold": cogs}
actual = {n: np.round(actual[n] if n in actual else revenue[n]) for n in NAMES}
budget = {n: np.round(budget[n]) for n in NAMES}
truth = pd.DataFrame([dict(year=int(YEAR[i]), month=int(MONTH[i]), line=n, section=SECTION[n], actual=actual[n][i], budget=budget[n][i])
                      for i in range(36) for n in NAMES])

# ------------------------------------------------------------------ deliberate damage
BLANKS = {(2024, 3, "Utilities"), (2024, 6, "Office Supplies"), (2024, 11, "Transport"), (2025, 2, "Bank Charges"), (2025, 5, "Utilities"), (2025, 9, "Repairs & Maintenance")}
EXTRA_ZERO = {(2023, 10, "Wholesale Sales"), (2024, 9, "Retail Sales"), (2025, 3, "Transport"), (2025, 8, "Marketing")}
EMPTY_SHEET = (2023, 7)                    # the July 2023 sheet was never filled in
DUP_SHEET = (2024, 10)                     # October 2024 was copied and left in the workbook twice

def spell(n):                              # most people use the standard name, many do not
    return random.choice(VARIANTS[n]) if random.random() < .38 else n
def amount_cell(v, year, style_text=0.0):
    if year == 2023: v = round(v / 1000, 1)
    s = f"{v:,.1f}" if year == 2023 else f"{v:,.0f}"
    if random.random() < style_text: return ("UGX " if year == 2025 else "") + s
    return v
def month_rows(year, m):
    i = (year - 2023) * 12 + m - 1
    out = []
    for n in NAMES:
        v = float(actual[n][i])
        if v == 0 and random.random() < .5: continue            # nothing paid: row simply left out
        out.append([n, v])
    return out, i

def totals(year, m):
    i = (year - 2023) * 12 + m - 1
    div = 1000 if year == 2023 else 1
    d = lambda ns: round(sum(round(float(actual[n][i]) / div, 1 if year == 2023 else 0) for n in ns), 1 if year == 2023 else 0)
    inc = d([n for n in NAMES if SECTION[n] == "Revenue"]); cg = d(["Cost of Goods Sold"]); ox = d(OPEX)
    return inc, cg, ox, round(inc - cg - ox, 1)

def write_layout_a(ws, year, m):                    # 2023
    ws["A1"] = BUSINESS; ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Monthly management accounts - {calendar.month_name[m]} {year}"
    ws["A3"] = "Amounts in thousands (UGX '000)"
    for c, h in zip("ABC", ["Account", "Amount", "Notes"]): ws[f"{c}5"] = h; ws[f"{c}5"].font = Font(bold=True)
    if (year, m) == EMPTY_SHEET: ws["A7"] = "to be updated"; return
    r = 6; rows, i = month_rows(year, m); inc, cg, ox, np_ = totals(year, m)
    sections = [("INCOME", "Revenue", "Total Income", inc), ("COST OF SALES", "Cost of sales", "Total Cost of Sales", cg),
                ("OPERATING EXPENSES", "Operating expense", "Total Expenses", ox)]
    for title, sec, tname, tv in sections:
        ws.cell(r, 1, title).font = Font(bold=True); r += 1
        for n, v in rows:
            if SECTION[n] != sec: continue
            ws.cell(r, 1, spell(n))
            cell = "" if (year, m, n) in BLANKS else amount_cell(v * (10 if (year, m, n) in EXTRA_ZERO else 1), year, .06)
            ws.cell(r, 2, cell if cell != "" else None)
            if random.random() < .03: ws.cell(r, 3, random.choice(["paid late", "check invoice", "est."]))
            r += 1
        ws.cell(r, 1, tname).font = Font(bold=True); ws.cell(r, 2, tv); r += 2
    ws.cell(r, 1, "NET PROFIT").font = Font(bold=True); ws.cell(r, 2, np_)

GROUP = {"Revenue": ["Income", "Income", "Revenue", "Sales"], "Cost of sales": ["Cost of sales", "COGS"],
         "Operating expense": ["Expense", "Expenses", "Expense", "Opex"]}
def write_layout_b(ws, year, m, header_row):         # 2024 and 2025
    if header_row > 1: ws["A1"] = f"{calendar.month_name[m]} {year} accounts"
    for c, h in zip("ABC", ["Line Item", "Group", "Amount (UGX)"]): ws[f"{c}{header_row}"] = h; ws[f"{c}{header_row}"].font = Font(bold=True)
    r = header_row + 1; rows, i = month_rows(year, m); inc, cg, ox, np_ = totals(year, m)
    neg = year == 2025
    for n, v in rows:
        sec = SECTION[n]
        ws.cell(r, 1, spell(n)); ws.cell(r, 2, random.choice(GROUP[sec]))
        v2 = v * (10 if (year, m, n) in EXTRA_ZERO else 1)
        if (year, m, n) in BLANKS: ws.cell(r, 3, None)
        else:
            if neg and sec != "Revenue": v2 = -v2
            ws.cell(r, 3, amount_cell(v2, year, .25 if year == 2025 else .08))
        r += 1
    r += 1
    for lab, val, sec in (("TOTAL INCOME", inc, "Revenue"), ("TOTAL COST OF SALES", cg, "c"), ("TOTAL EXPENSES", ox, "o")):
        ws.cell(r, 1, lab).font = Font(bold=True); ws.cell(r, 3, -val if (neg and sec != "Revenue") else val); r += 1
    ws.cell(r, 1, "NET PROFIT").font = Font(bold=True); ws.cell(r, 3, np_)

def sheet_name(year, m):
    if year == 2023: return {9: "Sept"}.get(m, MON[m - 1])
    if year == 2024: return random.choice([f"{MON[m-1]}-24", f"{MON[m-1]} 24", f"{calendar.month_name[m]} 2024"])
    return random.choice([f"{MON[m-1]} 2025", f"{MON[m-1]}-25", f"2025-{m:02d}"])

for year in (2023, 2024, 2025):
    wb = Workbook(); wb.remove(wb.active)
    for m in range(1, 13):
        ws = wb.create_sheet(sheet_name(year, m))
        if year == 2023: write_layout_a(ws, year, m)
        else: write_layout_b(ws, year, m, 3 if year == 2024 else 2)
        if (year, m) == DUP_SHEET:
            ws2 = wb.create_sheet(ws.title + " (2)")
            for row in ws.iter_rows():
                for c in row: ws2[c.coordinate] = c.value
    wb.save(RAW / f"accounts_{year}.xlsx")

# ------------------------------------------------------------------ budgets workbook (months across the page)
wb = Workbook(); wb.remove(wb.active)
for year, title in ((2025, "FY2025"), (2023, "2023 Budget"), (2024, "2024")):
    ws = wb.create_sheet(title); ws["A1"] = f"{BUSINESS} - Budget {year}"; ws["A2"] = "Approved by the owner in January"
    for j, h in enumerate(["Line"] + MON + ["Total"], 1): ws.cell(4, j, h).font = Font(bold=True)
    r = 5
    for n in NAMES:
        i0 = (year - 2023) * 12
        vals = [float(budget[n][i0 + k]) for k in range(12)]
        ws.cell(r, 1, spell(n))
        for k, v in enumerate(vals): ws.cell(r, 2 + k, v)
        tot = sum(vals) + (5000 if (year, n) == (2024, "Marketing") else 0)       # one stale total
        ws.cell(r, 14, tot); r += 1
wb.save(RAW / "budgets.xlsx")

ap = argparse.ArgumentParser(); ap.add_argument("--truth"); a = ap.parse_args()
if a.truth: truth.to_csv(a.truth, index=False)
y25 = truth[truth.year == 2025]
print("2025 revenue", y25[y25.section == "Revenue"].actual.sum(), "| 2025 opex actual vs budget %",
      round((y25[y25.section == "Operating expense"].actual.sum() / y25[y25.section == "Operating expense"].budget.sum() - 1) * 100, 2))
for n in ("Transport", "Marketing", "Utilities"):
    q = y25[y25.line == n]; print(n, round((q.actual.sum() / q.budget.sum() - 1) * 100, 2))
