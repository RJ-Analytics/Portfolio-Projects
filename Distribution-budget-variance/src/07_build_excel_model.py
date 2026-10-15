"""Step 7 - build the Excel variance model with live formulas (excel/variance_model.xlsx).

The workbook re-computes the volume / price / timing split, the quarterly bridge, the exception grid, the rolling forecast
and the margin trend from two input tables, so a finance user can change a threshold or a cut-off and see the result.
Python only writes inputs and formulas; LibreOffice (or Excel) calculates. Run recalc afterwards (run_all.py does it if available).
"""
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation
from config import PROCESSED, TABLES, EXCEL, FOCUS_YEAR, EXCEPTION_MIN_ABS_UGX, EXCEPTION_MIN_PCT

v = pd.read_csv(PROCESSED / "variance_monthly.csv")
ox = v[v.section == "Operating expense"].sort_values(["fiscal_year", "month_no", "budget_line_id", "depot_id"]).reset_index(drop=True)
line_order = pd.read_csv(TABLES / "opex_line_variance_fy.csv")
pnl = pd.read_csv(PROCESSED / "pnl_monthly.csv")

F = "Arial"
f_norm, f_bold = Font(name=F, size=10), Font(name=F, size=10, bold=True)
f_in = Font(name=F, size=10, color="0000FF")          # blue = input
f_link = Font(name=F, size=10, color="008000")        # green = pulled from another sheet
f_hdr = Font(name=F, size=10, bold=True, color="FFFFFF")
fill_hdr = PatternFill("solid", fgColor="0F4C5C"); fill_in = PatternFill("solid", fgColor="FFF2CC"); fill_sub = PatternFill("solid", fgColor="E8F1F4")
thin = Side(style="thin", color="BBBBBB")
NUM, NUM1, PCT = '#,##0;(#,##0);"-"', '#,##0.0;(#,##0.0);"-"', '0.0%;(0.0%);"-"'

wb = Workbook()


def header(ws, row, labels, col=1, widths=None):
    for i, t in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=t)
        c.font, c.fill, c.alignment = f_hdr, fill_hdr, Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 32


def style_range(ws, rng, font=f_norm, fmt=None, fill=None):
    for row in ws[rng]:
        for c in row:
            c.font = font
            if fmt: c.number_format = fmt
            if fill: c.fill = fill


# ============================================================= README
ws = wb.active; ws.title = "README"
lines = [
    ("Distribution co. - budget variance model (simulated data)", f_bold),
    ("", f_norm),
    ("Purpose: separate every operating-expense variance into VOLUME, PRICE/RATE and TIMING, rank the lines, list the exceptions and roll the forecast forward.", f_norm),
    ("", f_norm),
    ("How to use", f_bold),
    ("1. Assumptions: change the exception thresholds, the focus year and the forecast cut-off month (yellow cells).", f_norm),
    ("2. Opex_Data: one row per budget line x depot x month. Blue columns are inputs from the cleaned ledger and budget; black columns are formulas.", f_norm),
    ("3. Quarterly: budget, actual and the three-way split by quarter (check column must be zero).", f_norm),
    ("4. Line_Summary: full-year split by line. Rows were ordered by size when the workbook was built; ranks recalculate, order does not.", f_norm),
    ("5. Exceptions: line x month grid. A cell is an exception when |variance| >= the UGX threshold AND |variance| >= the % of budget threshold.", f_norm),
    ("6. Rolling_Forecast: full-year forecast at the chosen cut-off versus simply carrying the budget forward. Cut-off must be 3 to 11.", f_norm),
    ("7. Margin: monthly P&L inputs and quarterly operating margin. 8. Checks: everything must tie.", f_norm),
    ("", f_norm),
    ("Method", f_bold),
    ("Variable line:  Volume = (actual qty - budget qty) x budget rate.   Price/rate = actual variance - volume - timing.", f_norm),
    ("Fixed line:     all variance is price/rate.", f_norm),
    ("Lump-sum / phased line: Timing = monthly variance - (full-year variance x month budget / full-year budget). Nets to zero over the year.", f_norm),
    ("Variance = actual - budget. Positive = spent more than budget. Amounts in UGX unless a header says UGX m.", f_norm),
    ("", f_norm),
    ("Colour code: blue text = input; black = formula; green = pulled from another sheet; yellow fill = assumption you may change.", f_norm),
    ("All data in this workbook is simulated.", f_norm),
]
for i, (t, f) in enumerate(lines, 1):
    ws.cell(row=i, column=1, value=t).font = f
ws.column_dimensions["A"].width = 150
ws["A1"].font = Font(name=F, size=14, bold=True)

# ============================================================= Assumptions
wa = wb.create_sheet("Assumptions")
wa["A1"].value = "Assumptions (yellow = you can change)"; wa["A1"].font = f_bold
rows = [("Focus fiscal year", FOCUS_YEAR, "0"), ("Exception threshold: minimum |variance| (UGX)", EXCEPTION_MIN_ABS_UGX, NUM),
        ("Exception threshold: minimum |variance| as % of budget", EXCEPTION_MIN_PCT, "0%"),
        ("Forecast cut-off month (3 to 11)", 9, "0"), ("Months in the run-rate window", 3, "0")]
for i, (a, b, fmt) in enumerate(rows, 3):
    wa.cell(row=i, column=1, value=a).font = f_norm
    c = wa.cell(row=i, column=2, value=b); c.font, c.fill, c.number_format = f_in, fill_in, fmt
wa["A9"] = "The run-rate window is fixed at 3 months in the formulas; the cell documents the choice."; wa["A9"].font = Font(name=F, size=9, italic=True)
wa.column_dimensions["A"].width = 56; wa.column_dimensions["B"].width = 16
dv = DataValidation(type="whole", operator="between", formula1="3", formula2="11"); wa.add_data_validation(dv); dv.add("B6")
FYC, MINA, MINP, CUT = "Assumptions!$B$3", "Assumptions!$B$4", "Assumptions!$B$5", "Assumptions!$B$6"

# ============================================================= Opex_Data
wd = wb.create_sheet("Opex_Data")
cols = ["fiscal_year", "period", "month_no", "quarter", "depot_id", "budget_line_id", "budget_line", "cost_group", "behaviour",
        "timing_eligible", "budget_ugx", "actual_ugx", "budget_qty", "actual_qty",
        "variance", "volume", "FY variance (timing lines)", "FY budget (timing lines)", "timing", "price / rate", "check"]
header(wd, 1, cols)
n = len(ox)
for i, r in enumerate(ox.itertuples(index=False), 2):
    vals = [r.fiscal_year, r.period, r.month_no, f"Q{(r.month_no - 1) // 3 + 1}", r.depot_id, r.budget_line_id, r.budget_line,
            r.cost_group, r.behaviour, r.timing_eligible, round(r.budget_ugx, 2), round(r.actual_ugx, 2),
            None if pd.isna(r.qty_b) else round(r.qty_b, 3), None if pd.isna(r.qty_a) else round(r.qty_a, 3)]
    for j, x in enumerate(vals, 1):
        c = wd.cell(row=i, column=j, value=x); c.font = f_in
    R = lambda col: f"${col}$2:${col}${n + 1}"
    wd.cell(row=i, column=15, value=f"=L{i}-K{i}")
    wd.cell(row=i, column=16, value=f'=IF(AND(I{i}="Variable",N(M{i})>0,N(N{i})>0,K{i}>0),(N{i}-M{i})*K{i}/M{i},0)')
    wd.cell(row=i, column=17, value=f'=IF(J{i}="Y",SUMIFS({R("O")},{R("A")},A{i},{R("E")},E{i},{R("F")},F{i}),0)')
    wd.cell(row=i, column=18, value=f'=IF(J{i}="Y",SUMIFS({R("K")},{R("A")},A{i},{R("E")},E{i},{R("F")},F{i}),0)')
    wd.cell(row=i, column=19, value=f'=IF(AND(J{i}="Y",R{i}>0),O{i}-Q{i}*K{i}/R{i},0)')
    wd.cell(row=i, column=20, value=f"=O{i}-P{i}-S{i}")
    wd.cell(row=i, column=21, value=f"=ROUND(O{i}-P{i}-S{i}-T{i},2)")
    for j in range(15, 22):
        wd.cell(row=i, column=j).font = f_norm
    for j in (11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21):
        wd.cell(row=i, column=j).number_format = NUM
wd.freeze_panes = "H2"; wd.auto_filter.ref = f"A1:U{n + 1}"
for j, w in enumerate([8, 9, 7, 8, 8, 10, 30, 22, 10, 9, 14, 14, 12, 12, 13, 13, 14, 14, 13, 13, 8], 1):
    wd.column_dimensions[L(j)].width = w
rng = lambda col: f"Opex_Data!${col}$2:${col}${n + 1}"

# ============================================================= Quarterly
wq = wb.create_sheet("Quarterly")
wq["A1"] = "Operating expenses: budget vs actual and what is inside the variance (UGX m)"; wq["A1"].font = f_bold
for blk, (ytxt, top) in enumerate((("focus", 3), ("prior", 12))):
    wq.cell(row=top, column=1, value="Fiscal year:").font = f_bold
    c = wq.cell(row=top, column=2, value=f"={FYC}" if blk == 0 else f"={FYC}-1"); c.font = f_link
    header(wq, top + 1, ["Quarter", "Budget", "Actual", "Variance", "Variance %", "Volume", "Price / rate", "Timing", "Check (=0)"])
    for k, q in enumerate(["Q1", "Q2", "Q3", "Q4"]):
        r = top + 2 + k
        wq.cell(row=r, column=1, value=q).font = f_norm
        for col, src in zip("BCFGH", ("K", "L", "P", "T", "S")):
            wq[f"{col}{r}"] = f"=SUMIFS({rng(src)},{rng('A')},$B${top},{rng('D')},$A{r})/1000000"
        wq[f"D{r}"] = f"=C{r}-B{r}"; wq[f"E{r}"] = f"=IF(B{r}>0,D{r}/B{r},0)"; wq[f"I{r}"] = f"=ROUND(D{r}-F{r}-G{r}-H{r},4)"
    r = top + 6
    wq.cell(row=r, column=1, value="Full year").font = f_bold
    for col in "BCDFGHI":
        wq[f"{col}{r}"] = f"=SUM({col}{top + 2}:{col}{top + 5})"
    wq[f"E{r}"] = f"=IF(B{r}>0,D{r}/B{r},0)"
    for rr in range(top + 2, top + 7):
        for col in "ABCDEFGHI":
            c = wq[f"{col}{rr}"]; c.font = f_bold if rr == top + 6 else f_norm
            c.number_format = PCT if col == "E" else NUM1 if col != "A" else "General"
        if rr == top + 6:
            for col in "ABCDEFGHI": wq[f"{col}{rr}"].fill = fill_sub
for col, w in zip("ABCDEFGHI", [12, 12, 12, 12, 12, 12, 13, 12, 11]): wq.column_dimensions[col].width = w
ch = BarChart(); ch.type = "col"; ch.title = "Focus year: budget vs actual opex (UGX m)"; ch.height, ch.width = 7.5, 13
ch.add_data(Reference(wq, min_col=2, max_col=3, min_row=4, max_row=8), titles_from_data=True); ch.set_categories(Reference(wq, min_col=1, min_row=5, max_row=8))
wq.add_chart(ch, "K3")
ch2 = BarChart(); ch2.type = "col"; ch2.grouping = "stacked"; ch2.overlap = 100; ch2.title = "Focus year: variance split (UGX m)"; ch2.height, ch2.width = 7.5, 13
ch2.add_data(Reference(wq, min_col=6, max_col=8, min_row=4, max_row=8), titles_from_data=True); ch2.set_categories(Reference(wq, min_col=1, min_row=5, max_row=8))
wq.add_chart(ch2, "K19")

# ============================================================= Line_Summary
wl = wb.create_sheet("Line_Summary")
wl["A1"] = "Full-year variance by budget line (UGX m), focus year"; wl["A1"].font = f_bold
header(wl, 3, ["Line id", "Budget line", "Cost group", "Timing line?", "Budget", "Actual", "Variance", "Variance %", "Volume", "Price / rate", "Timing",
               "|Variance|", "Rank", "Cumulative share"])
info = ox.drop_duplicates("budget_line_id").set_index("budget_line_id")
for k, row in enumerate(line_order.itertuples(), 4):
    wl.cell(row=k, column=1, value=row.budget_line_id).font = f_in
    wl.cell(row=k, column=2, value=row.budget_line).font = f_norm
    wl.cell(row=k, column=3, value=row.cost_group).font = f_norm
    wl.cell(row=k, column=4, value=info.loc[row.budget_line_id, "timing_eligible"]).font = f_in
    for col, src in zip("EFIJK", ("K", "L", "P", "T", "S")):
        wl[f"{col}{k}"] = f"=SUMIFS({rng(src)},{rng('A')},{FYC},{rng('F')},$A{k})/1000000"
    wl[f"G{k}"] = f"=F{k}-E{k}"; wl[f"H{k}"] = f"=IF(E{k}>0,G{k}/E{k},0)"; wl[f"L{k}"] = f"=ABS(G{k})"
    wl[f"M{k}"] = f"=RANK(L{k},$L$4:$L${3 + len(line_order)})"; wl[f"N{k}"] = f"=SUM($L$4:L{k})/SUM($L$4:$L${3 + len(line_order)})"
    for col in "EFGIJKL": wl[f"{col}{k}"].number_format = NUM1
    wl[f"H{k}"].number_format = PCT; wl[f"N{k}"].number_format = PCT
    for col in "EFGHIJKLMN": wl[f"{col}{k}"].font = f_norm
last = 3 + len(line_order); t = last + 1
wl[f"B{t}"] = "Total"; 
for col in "EFGIJKL": wl[f"{col}{t}"] = f"=SUM({col}4:{col}{last})"; wl[f"{col}{t}"].number_format = NUM1
wl[f"H{t}"] = f"=G{t}/E{t}"; wl[f"H{t}"].number_format = PCT
for col in "BEFGHIJKL": wl[f"{col}{t}"].font = f_bold; wl[f"{col}{t}"].fill = fill_sub
for col, w in zip("ABCDEFGHIJKLMN", [9, 32, 24, 9, 10, 10, 10, 10, 10, 11, 10, 11, 7, 13]): wl.column_dimensions[col].width = w
wl.freeze_panes = "C4"

# ============================================================= Exceptions
we = wb.create_sheet("Exceptions")
we["A1"] = "Exception grid: which budget lines moved enough to deserve a conversation? (focus year, UGX m)"; we["A1"].font = f_bold
we["A2"] = "Highlighted = |variance| >= UGX threshold and >= % threshold (Assumptions). Everything else is noise at this level."; we["A2"].font = Font(name=F, size=9, italic=True)
ids = list(line_order.budget_line_id); names = list(line_order.budget_line); m_n = len(ids)
blocks = {"Budget": 5, "Actual": 5 + m_n + 4, "Variance": 5 + 2 * (m_n + 4), "Exception flag (1 = review)": 5 + 3 * (m_n + 4)}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
for title, top in blocks.items():
    we.cell(row=top - 1, column=1, value=title).font = f_bold
    header(we, top, ["Line id", "Budget line"] + MONTHS + ["Total"])
    for k, (lid, nm) in enumerate(zip(ids, names), top + 1):
        we.cell(row=k, column=1, value=lid).font = f_norm; we.cell(row=k, column=2, value=nm).font = f_norm
        for mth in range(1, 13):
            col = L(2 + mth); c = we[f"{col}{k}"]
            kb, ka, kv = top - 0, 0, 0
            if title == "Budget":
                c.value = f"=SUMIFS({rng('K')},{rng('A')},{FYC},{rng('F')},$A{k},{rng('C')},{mth})/1000000"
            elif title == "Actual":
                c.value = f"=SUMIFS({rng('L')},{rng('A')},{FYC},{rng('F')},$A{k},{rng('C')},{mth})/1000000"
            elif title == "Variance":
                c.value = f"={col}{k - (blocks['Variance'] - blocks['Actual'])}-{col}{k - (blocks['Variance'] - blocks['Budget'])}"
            else:
                vr = k - (blocks["Exception flag (1 = review)"] - blocks["Variance"]); bd = k - (blocks["Exception flag (1 = review)"] - blocks["Budget"])
                c.value = f"=IF(AND(ABS({col}{vr})*1000000>={MINA},IF({col}{bd}>0,ABS({col}{vr})/{col}{bd}>={MINP},TRUE)),1,0)"
            c.font = f_norm; c.number_format = NUM1 if title != "Exception flag (1 = review)" else "0"
        tc = we[f"O{k}"]; tc.value = f"=SUM(C{k}:N{k})"; tc.font = f_bold; tc.number_format = NUM1 if title != "Exception flag (1 = review)" else "0"
    tr = top + 1 + m_n
    we.cell(row=tr, column=2, value="Total" if title != "Exception flag (1 = review)" else "Exceptions per month").font = f_bold
    for mth in range(1, 14):
        col = L(2 + mth); we[f"{col}{tr}"] = f"=SUM({col}{top + 1}:{col}{tr - 1})"; we[f"{col}{tr}"].font = f_bold
        we[f"{col}{tr}"].number_format = NUM1 if title != "Exception flag (1 = review)" else "0"; we[f"{col}{tr}"].fill = fill_sub
vt, ft = blocks["Variance"], blocks["Exception flag (1 = review)"]
we.conditional_formatting.add(f"C{vt + 1}:N{vt + m_n}", FormulaRule(formula=[f"C{ft + 1}=1"], fill=PatternFill("solid", bgColor="F4B6A6", fgColor="F4B6A6")))
we.column_dimensions["A"].width = 9; we.column_dimensions["B"].width = 32
for mth in range(1, 14): we.column_dimensions[L(2 + mth)].width = 9
we.freeze_panes = "C5"

# ============================================================= Rolling_Forecast
wr = wb.create_sheet("Rolling_Forecast")
wr["A1"] = "Rolling forecast vs carrying the budget (UGX m), focus year"; wr["A1"].font = f_bold
wr["A2"] = "Cut-off month:"; wr["B2"] = f"={CUT}"; wr["B2"].font = f_link; wr["A2"].font = f_bold
wr["D2"] = "Timing lines: forecast = MAX(full-year budget, YTD actual). Other lines: YTD actual + remaining budget x (actual/budget over last 3 months)."
wr["D2"].font = Font(name=F, size=9, italic=True)
hd = ["Line id", "Budget line", "Timing line?", "FY budget", "YTD budget", "YTD actual", "Last-3m actual", "Last-3m budget", "Run-rate ratio",
      "Remaining budget", "FY static (carry budget)", "FY rolling", "FY actual", "Static error %", "Rolling error %", "|Static error|", "|Rolling error|"]
header(wr, 4, hd)
for k, (lid, nm) in enumerate(zip(ids, names), 5):
    wr[f"A{k}"] = lid; wr[f"B{k}"] = nm; wr[f"C{k}"] = info.loc[lid, "timing_eligible"]
    wr[f"A{k}"].font = f_norm; wr[f"B{k}"].font = f_norm; wr[f"C{k}"].font = f_in
    base = f"{rng('F')},$A{k},{rng('A')},{FYC}"
    wr[f"D{k}"] = f"=SUMIFS({rng('K')},{base})/1000000"
    wr[f"E{k}"] = f'=SUMIFS({rng("K")},{base},{rng("C")},"<="&$B$2)/1000000'
    wr[f"F{k}"] = f'=SUMIFS({rng("L")},{base},{rng("C")},"<="&$B$2)/1000000'
    wr[f"G{k}"] = f'=SUMIFS({rng("L")},{base},{rng("C")},"<="&$B$2,{rng("C")},">"&($B$2-3))/1000000'
    wr[f"H{k}"] = f'=SUMIFS({rng("K")},{base},{rng("C")},"<="&$B$2,{rng("C")},">"&($B$2-3))/1000000'
    wr[f"I{k}"] = f"=IF(H{k}>0,G{k}/H{k},1)"
    wr[f"J{k}"] = f"=D{k}-E{k}"
    wr[f"K{k}"] = f"=F{k}+J{k}"
    wr[f"L{k}"] = f'=IF(C{k}="Y",MAX(D{k},F{k}),F{k}+J{k}*I{k})'
    wr[f"M{k}"] = f"=SUMIFS({rng('L')},{base})/1000000"
    wr[f"N{k}"] = f"=IF(M{k}<>0,K{k}/M{k}-1,0)"; wr[f"O{k}"] = f"=IF(M{k}<>0,L{k}/M{k}-1,0)"
    wr[f"P{k}"] = f"=ABS(K{k}-M{k})"; wr[f"Q{k}"] = f"=ABS(L{k}-M{k})"
    for col in "DEFGHJKLMPQ": wr[f"{col}{k}"].number_format = NUM1
    wr[f"I{k}"].number_format = "0.00"; wr[f"N{k}"].number_format = PCT; wr[f"O{k}"].number_format = PCT
    for col in "DEFGHIJKLMNOPQ": wr[f"{col}{k}"].font = f_norm
tl = 5 + m_n
wr[f"B{tl}"] = "Total opex"
for col in "DEFGHJKLMPQ": wr[f"{col}{tl}"] = f"=SUM({col}5:{col}{tl - 1})"; wr[f"{col}{tl}"].number_format = NUM1
wr[f"N{tl}"] = f"=K{tl}/M{tl}-1"; wr[f"O{tl}"] = f"=L{tl}/M{tl}-1"; wr[f"N{tl}"].number_format = PCT; wr[f"O{tl}"].number_format = PCT
wr[f"B{tl + 1}"] = "Line-level error (sum |error| / actual)"; wr[f"N{tl + 1}"] = f"=P{tl}/M{tl}"; wr[f"O{tl + 1}"] = f"=Q{tl}/M{tl}"
wr[f"N{tl + 1}"].number_format = PCT; wr[f"O{tl + 1}"].number_format = PCT
for r_ in (tl, tl + 1):
    for col in "BDEFGHIJKLMNOPQ": wr[f"{col}{r_}"].font = f_bold; wr[f"{col}{r_}"].fill = fill_sub
for col, w in zip("ABCDEFGHIJKLMNOPQ", [9, 32, 9, 10, 10, 10, 11, 11, 10, 11, 12, 11, 10, 10, 10, 10, 10]): wr.column_dimensions[col].width = w
wr.freeze_panes = "C5"

# ============================================================= Margin
wm = wb.create_sheet("Margin")
wm["A1"] = "Monthly P&L inputs (UGX) and quarterly operating margin"; wm["A1"].font = f_bold
mp = pnl.groupby(["fiscal_year", "month_no", "section"])[["actual_ugx", "budget_ugx"]].sum().unstack("section")
mp = mp.reset_index()
header(wm, 3, ["fiscal_year", "month_no", "quarter", "revenue (actual)", "cost of sales (actual)", "opex (actual)", "revenue (budget)", "cost of sales (budget)", "opex (budget)"])
for k, r in enumerate(mp.itertuples(index=False), 4):
    fy_, mo = int(r[0]), int(r[1])
    vals = [fy_, mo, f"{fy_} Q{(mo - 1) // 3 + 1}", r[2 + 0 * 0], None, None, None, None, None]
    d = {s: (mp.loc[k - 4, ("actual_ugx", s)], mp.loc[k - 4, ("budget_ugx", s)]) for s in ["Revenue", "Cost of sales", "Operating expense"]}
    vals = [fy_, mo, f"{fy_} Q{(mo - 1) // 3 + 1}", d["Revenue"][0], d["Cost of sales"][0], d["Operating expense"][0],
            d["Revenue"][1], d["Cost of sales"][1], d["Operating expense"][1]]
    for j, x in enumerate(vals, 1):
        c = wm.cell(row=k, column=j, value=x if j <= 3 else round(float(x), 2)); c.font = f_in
        if j > 3: c.number_format = NUM
mn = 4 + len(mp) - 1
header(wm, 3, ["Quarter", "Revenue", "Gross margin %", "Opex", "Operating profit", "Operating margin %", "Budget operating margin %"], col=12)
quarters = [f"{y} Q{q}" for y in (2024, 2025) for q in (1, 2, 3, 4)]
sq = lambda col, k: f"SUMIFS(${col}$4:${col}${mn},$C$4:$C${mn},$L{k})"
for k, q in enumerate(quarters, 4):
    wm[f"L{k}"] = q; wm[f"L{k}"].font = f_norm
    wm[f"M{k}"] = f"={sq('D', k)}/1000000"
    wm[f"N{k}"] = f"=({sq('D', k)}-{sq('E', k)})/{sq('D', k)}"
    wm[f"O{k}"] = f"={sq('F', k)}/1000000"
    wm[f"P{k}"] = f"=({sq('D', k)}-{sq('E', k)}-{sq('F', k)})/1000000"
    wm[f"Q{k}"] = f"=P{k}/M{k}"
    wm[f"R{k}"] = f"=({sq('G', k)}-{sq('H', k)}-{sq('I', k)})/{sq('G', k)}"
    for col in "MOP": wm[f"{col}{k}"].number_format = NUM1
    for col in "NQR": wm[f"{col}{k}"].number_format = PCT
    for col in "MNOPQR": wm[f"{col}{k}"].font = f_norm
lc = LineChart(); lc.title = "Operating margin by quarter"; lc.height, lc.width = 8, 15
lc.add_data(Reference(wm, min_col=17, max_col=18, min_row=3, max_row=11), titles_from_data=True); lc.set_categories(Reference(wm, min_col=12, min_row=4, max_row=11))
wm.add_chart(lc, "L14")
for col, w in zip("ABCDEFGHIJKLMNOPQR", [10, 9, 10, 15, 15, 15, 15, 15, 15, 3, 10, 12, 12, 12, 13, 13, 13, 14]): wm.column_dimensions[col].width = w

# ============================================================= Checks
wk = wb.create_sheet("Checks")
wk["A1"] = "Checks (every status must read OK)"; wk["A1"].font = f_bold
header(wk, 3, ["Check", "Workbook", "Reference", "Difference", "Status"])
fy_tbl = pd.read_csv(TABLES / "pnl_fy.csv").set_index("fiscal_year")
bt = pd.read_csv(TABLES / "forecast_backtest.csv")
q3 = pd.read_csv(TABLES / "opex_quarterly_variance.csv").set_index("quarter")
checks = [
    ("Focus-year opex actual (UGX m): Quarterly vs Margin sheet", "=Quarterly!C9", f"=SUMIFS(Margin!$F$4:$F${mn},Margin!$A$4:$A${mn},{FYC})/1000000", 0.01),
    ("Focus-year opex actual vs Python pnl_fy (UGX m)", "=Quarterly!C9", float(round(fy_tbl.loc[FOCUS_YEAR, "actual_opex"] / 1e6, 4)), 0.01),
    ("Focus-year opex budget vs Python (UGX m)", "=Quarterly!B9", float(round(fy_tbl.loc[FOCUS_YEAR, "budget_opex"] / 1e6, 4)), 0.01),
    ("Q3 timing effect vs Python (UGX m)", "=Quarterly!H7", float(round(q3.loc[f"{FOCUS_YEAR} Q3", "timing_ugx"] / 1e6, 4)), 0.01),
    ("Q3 price/rate effect vs Python (UGX m)", "=Quarterly!G7", float(round(q3.loc[f"{FOCUS_YEAR} Q3", "price_ugx"] / 1e6, 4)), 0.01),
    ("Q3 volume effect vs Python (UGX m)", "=Quarterly!F7", float(round(q3.loc[f"{FOCUS_YEAR} Q3", "volume_ugx"] / 1e6, 4)), 0.01),
    ("Split adds up on every data row (sum of check column)", f"=SUMPRODUCT(ABS(Opex_Data!$U$2:$U${n + 1}))", 0, 0.01),
    ("Line_Summary total variance = Quarterly full-year variance", f"=Line_Summary!G{last + 1}", "=Quarterly!D9", 0.01),
    ("Operating margin, Q4 of focus year vs Python", "=Margin!Q11", float(pd.read_csv(TABLES / "pnl_quarterly.csv").set_index("quarter").loc[f"{FOCUS_YEAR} Q4", "actual_operating_margin"]), 0.0001),
    ("Rolling FY forecast at chosen cut-off (UGX m) vs Python back-test", f"=Rolling_Forecast!L{tl}",
     f"=INDEX({{{','.join(str(round(x / 1e6, 4)) for x in bt.fy_rolling_forecast)}}},{CUT}/3)", 0.01),
]
for k, (name, a, b, tol) in enumerate(checks, 4):
    wk[f"A{k}"] = name; wk[f"B{k}"] = a; wk[f"C{k}"] = b; wk[f"D{k}"] = f"=B{k}-C{k}"
    wk[f"E{k}"] = f'=IF(ABS(D{k})<={tol},"OK","CHECK")'
    for col in "ABCDE": wk[f"{col}{k}"].font = f_norm
    for col in "BCD": wk[f"{col}{k}"].number_format = "#,##0.0000"
wk["A16"] = "The last check only compares at cut-offs 3, 6 or 9 (the back-test cut-offs); at other cut-offs it is not applicable."; wk["A16"].font = Font(name=F, size=9, italic=True)
wk.column_dimensions["A"].width = 70
for col in "BCDE": wk.column_dimensions[col].width = 16

order = ["README", "Assumptions", "Quarterly", "Line_Summary", "Exceptions", "Rolling_Forecast", "Margin", "Opex_Data", "Checks"]
wb._sheets = [wb[s] for s in order]
wb.save(EXCEL / "variance_model.xlsx")
print("saved", EXCEL / "variance_model.xlsx", "| data rows:", n)
