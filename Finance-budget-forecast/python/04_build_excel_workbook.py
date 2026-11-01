"""
Step 4 - Build the Excel workbook: budget vs actual and the forecast model, all with live formulas.

Reads  : data/clean/*.csv, data/output/budget_vs_actual_2025.csv
Writes : excel/budget_vs_actual_and_forecast.xlsx
Only the raw inputs (blue) are typed in. Every other number is a formula, so you can change an input and watch the model update.
Run:  python python/04_build_excel_workbook.py
"""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side

ROOT = Path(__file__).resolve().parent.parent
acc = pd.read_csv(ROOT / "data/clean/accounts_monthly_clean.csv", parse_dates=["month_start"])
summ = pd.read_csv(ROOT / "data/clean/monthly_summary.csv", parse_dates=["month_start"])
order = pd.read_csv(ROOT / "data/output/budget_vs_actual_2025.csv").line.tolist()[:-1]       # lines, worst overspend first
(ROOT / "excel").mkdir(exist_ok=True)

F = "Arial"
BASE, BOLD = Font(name=F, size=10), Font(name=F, size=10, bold=True)
INPUT = Font(name=F, size=10, color="0000FF")                       # blue = typed-in input
LINK = Font(name=F, size=10, color="008000")                        # green = pulled from another sheet
TITLE, NOTE = Font(name=F, size=14, bold=True), Font(name=F, size=9, italic=True, color="5B6B82")
HEAD_FILL, TOT_FILL, KEY_FILL = PatternFill("solid", fgColor="EAF0F7"), PatternFill("solid", fgColor="F3F5F8"), PatternFill("solid", fgColor="FFFF00")
THIN = Border(bottom=Side(style="thin", color="B8C4D4"))
MONEY, PCT, IDX = '#,##0;(#,##0);"-"', '0.0%;(0.0%);"-"', "0.000"

def put(ws, ref, value, font=BASE, fmt=None, fill=None, align=None):
    c = ws[ref]; c.value = value; c.font = font
    if fmt: c.number_format = fmt
    if fill: c.fill = fill
    if align: c.alignment = Alignment(horizontal=align)
    return c
def header(ws, row, labels, col0=1):
    for j, lab in enumerate(labels):
        c = ws.cell(row, col0 + j, lab); c.font = BOLD; c.fill = HEAD_FILL; c.border = THIN; c.alignment = Alignment(horizontal="center", wrap_text=True)

wb = Workbook()

# ============================================================ Data_2025 (inputs)
wd = wb.active; wd.title = "Data_2025"
header(wd, 1, ["Month", "Line", "Section", "Budget", "Actual"])
d25 = acc[(acc.year == 2025) & (acc.section == "Operating expense")].sort_values(["line", "month_start"])
for i, r in enumerate(d25.itertuples(), 2):
    put(wd, f"A{i}", r.month_start.to_pydatetime(), INPUT, "mmm yyyy"); put(wd, f"B{i}", r.line, INPUT); put(wd, f"C{i}", r.section, INPUT)
    put(wd, f"D{i}", float(r.budget), INPUT, MONEY); put(wd, f"E{i}", float(r.actual), INPUT, MONEY)
for col, w in zip("ABCDE", (11, 24, 20, 13, 13)): wd.column_dimensions[col].width = w
wd.freeze_panes = "A2"

# ============================================================ Budget_vs_Actual
ws = wb.create_sheet("Budget_vs_Actual")
put(ws, "A1", "2025 operating costs: budget vs actual", TITLE)
put(ws, "A2", "Flag threshold (+/-)", BOLD); put(ws, "B2", 0.01, INPUT, "0.0%", KEY_FILL)
put(ws, "C2", "Lines further than this from budget are flagged. Variance = Actual - Budget, so a positive number means overspent.", NOTE)
header(ws, 4, ["Cost line", "Budget", "Actual", "Variance", "Variance %", "Share of net overspend", "Status"])
n = len(order); r0, r1 = 5, 4 + n; rt = r1 + 1
for i, line in enumerate(order, r0):
    put(ws, f"A{i}", line)
    put(ws, f"B{i}", f"=SUMIFS(Data_2025!$D:$D,Data_2025!$B:$B,$A{i})", LINK, MONEY)
    put(ws, f"C{i}", f"=SUMIFS(Data_2025!$E:$E,Data_2025!$B:$B,$A{i})", LINK, MONEY)
    put(ws, f"D{i}", f"=C{i}-B{i}", BASE, MONEY)
    put(ws, f"E{i}", f"=IF(B{i}=0,0,D{i}/B{i})", BASE, PCT)
    put(ws, f"F{i}", f"=IF($D${rt}=0,0,D{i}/$D${rt})", BASE, PCT)
    put(ws, f"G{i}", f'=IF(E{i}>$B$2,"Over budget",IF(E{i}<-$B$2,"Under budget","On budget"))')
put(ws, f"A{rt}", "TOTAL OPERATING COSTS", BOLD, fill=TOT_FILL)
for col in "BCD": put(ws, f"{col}{rt}", f"=SUM({col}{r0}:{col}{r1})", BOLD, MONEY, TOT_FILL)
put(ws, f"E{rt}", f"=IF(B{rt}=0,0,D{rt}/B{rt})", BOLD, PCT, TOT_FILL); put(ws, f"F{rt}", f"=SUM(F{r0}:F{r1})", BOLD, PCT, TOT_FILL)
put(ws, f"G{rt}", f'=IF(E{rt}>$B$2,"Over budget",IF(E{rt}<-$B$2,"Under budget","On budget"))', BOLD, fill=TOT_FILL)
put(ws, f"A{rt+2}", "Transport + Marketing share of the net overspend", BOLD)
put(ws, f"F{rt+2}", f'=SUMIFS(D{r0}:D{r1},A{r0}:A{r1},"Transport")/D{rt}+SUMIFS(D{r0}:D{r1},A{r0}:A{r1},"Marketing")/D{rt}', BOLD, PCT)
red, green = PatternFill("solid", bgColor="F8D7D3"), PatternFill("solid", bgColor="D5EBD9")
ws.conditional_formatting.add(f"E{r0}:E{r1}", CellIsRule(operator="greaterThan", formula=["$B$2"], fill=red))
ws.conditional_formatting.add(f"E{r0}:E{r1}", CellIsRule(operator="lessThan", formula=["-$B$2"], fill=green))
for col, w in zip("ABCDEFG", (26, 13, 13, 13, 12, 16, 14)): ws.column_dimensions[col].width = w
ch = BarChart(); ch.type = "bar"; ch.title = "Variance % by cost line (positive = overspent)"; ch.legend = None
ch.add_data(Reference(ws, min_col=5, min_row=4, max_row=r1), titles_from_data=True); ch.set_categories(Reference(ws, min_col=1, min_row=r0, max_row=r1))
ch.height, ch.width = 8.5, 17; ch.y_axis.number_format = "0%"; ch.x_axis.scaling.orientation = "maxMin"
ch.y_axis.delete = False; ch.x_axis.delete = False; ch.x_axis.tickLblPos = "low"
ws.add_chart(ch, f"A{rt+4}")

# ============================================================ Monthly_Variance
wm = wb.create_sheet("Monthly_Variance")
put(wm, "A1", "2025 cost variance by line and month (Actual - Budget)", TITLE)
put(wm, "A2", "Positive = overspent that month. Built with SUMIFS on the Data_2025 sheet.", NOTE)
months = sorted(d25.month_start.unique())
header(wm, 4, ["Cost line"] + [""] * 12 + ["Full year"])
for j, m in enumerate(months, 2):
    c = wm.cell(4, j, pd.Timestamp(m).to_pydatetime()); c.number_format = "mmm"; c.font = BOLD; c.fill = HEAD_FILL; c.alignment = Alignment(horizontal="center"); c.border = THIN
for i, line in enumerate(order, 5):
    put(wm, f"A{i}", line)
    for j in range(2, 14):
        col = wm.cell(4, j).column_letter
        put(wm, f"{col}{i}", f"=SUMIFS(Data_2025!$E:$E,Data_2025!$B:$B,$A{i},Data_2025!$A:$A,{col}$4)-SUMIFS(Data_2025!$D:$D,Data_2025!$B:$B,$A{i},Data_2025!$A:$A,{col}$4)", LINK, MONEY)
    put(wm, f"N{i}", f"=SUM(B{i}:M{i})", BOLD, MONEY)
rt2 = 5 + n
put(wm, f"A{rt2}", "TOTAL", BOLD, fill=TOT_FILL)
for j in range(2, 15):
    col = wm.cell(4, j).column_letter; put(wm, f"{col}{rt2}", f"=SUM({col}5:{col}{rt2-1})", BOLD, MONEY, TOT_FILL)
put(wm, f"A{rt2+1}", "Running total of overspend", BOLD)
put(wm, f"B{rt2+1}", f"=B{rt2}", BASE, MONEY)
for j in range(3, 14):
    col, prev = wm.cell(4, j).column_letter, wm.cell(4, j - 1).column_letter
    put(wm, f"{col}{rt2+1}", f"={prev}{rt2+1}+{col}{rt2}", BASE, MONEY)
wm.conditional_formatting.add(f"B5:M{rt2-1}", CellIsRule(operator="greaterThan", formula=["0"], fill=red))
wm.conditional_formatting.add(f"B5:M{rt2-1}", CellIsRule(operator="lessThan", formula=["0"], fill=green))
wm.column_dimensions["A"].width = 26
for j in range(2, 15): wm.column_dimensions[wm.cell(4, j).column_letter].width = 10.5
wm.freeze_panes = "B5"

# ============================================================ Backtest
wb_ = wb.create_sheet("Backtest")
put(wb_, "A1", "Backtest: fit on Jan 2023 - Jun 2025, forecast Jul - Dec 2025, compare with what happened", TITLE)
put(wb_, "A2", "Revenue is typed in (blue). The trend and seasonal index use only the first 30 months; the last 6 months are the exam.", NOTE)
header(wb_, 7, ["t", "Month", "Calendar month", "Revenue", "Trend (fitted on first 30)", "Actual / trend"])
R0 = 8
for i, r in enumerate(summ.itertuples(), R0):
    k = i - R0
    put(wb_, f"A{i}", k, INPUT); put(wb_, f"B{i}", r.month_start.to_pydatetime(), INPUT, "mmm yyyy")
    put(wb_, f"C{i}", f"=MONTH(B{i})"); put(wb_, f"D{i}", float(r.revenue), INPUT, MONEY)
    put(wb_, f"E{i}", f"=$L$9+$L$8*A{i}", BASE, MONEY)
    if k < 30: put(wb_, f"F{i}", f"=D{i}/E{i}", BASE, "0.000")
last_train, first_test, last_row = R0 + 29, R0 + 30, R0 + 35
put(wb_, "K7", "Training fit", BOLD, fill=HEAD_FILL); put(wb_, "L7", "", fill=HEAD_FILL)
put(wb_, "K8", "Slope (per month)"); put(wb_, "L8", f"=SLOPE(D{R0}:D{last_train},A{R0}:A{last_train})", BASE, MONEY)
put(wb_, "K9", "Intercept"); put(wb_, "L9", f"=INTERCEPT(D{R0}:D{last_train},A{R0}:A{last_train})", BASE, MONEY)
header(wb_, 12, ["Calendar month", "Average ratio", "Seasonal index"], col0=11)
for m in range(1, 13):
    r = 12 + m
    put(wb_, f"K{r}", m, INPUT, align="center")
    put(wb_, f"L{r}", f"=AVERAGEIF($C${R0}:$C${last_train},K{r},$F${R0}:$F${last_train})", BASE, IDX)
    put(wb_, f"M{r}", f"=L{r}/AVERAGE($L$13:$L$24)", BASE, IDX)
header(wb_, 47, ["Month", "Actual", "1 Naive (repeat June)", "2 Same month last year", "3 Trend only", "4 Trend x seasonal index", "Error % (method 4)"])
for k in range(6):
    r, src = 48 + k, first_test + k
    put(wb_, f"A{r}", f"=B{src}", LINK, "mmm yyyy"); put(wb_, f"B{r}", f"=D{src}", LINK, MONEY)
    put(wb_, f"C{r}", f"=$D${last_train}", BASE, MONEY); put(wb_, f"D{r}", f"=D{src-12}", BASE, MONEY)
    put(wb_, f"E{r}", f"=E{src}", BASE, MONEY); put(wb_, f"F{r}", f"=E{src}*INDEX($M$13:$M$24,C{src})", BASE, MONEY)
    put(wb_, f"G{r}", f"=(F{r}-B{r})/B{r}", BASE, PCT)
put(wb_, "A55", "MAPE (average % error)", BOLD, fill=TOT_FILL); put(wb_, "B55", "", fill=TOT_FILL)
for col in "CDEF": put(wb_, f"{col}55", f"=SUMPRODUCT(ABS({col}48:{col}53-$B$48:$B$53)/$B$48:$B$53)/6", BOLD, PCT, TOT_FILL)
put(wb_, "A56", "Bias (average signed error)", BOLD)
for col in "CDEF": put(wb_, f"{col}56", f"=SUMPRODUCT(({col}48:{col}53-$B$48:$B$53)/$B$48:$B$53)/6", BASE, PCT)
put(wb_, "A57", "Spread of method-4 errors (sample st. dev.)", BOLD); put(wb_, "G57", "=STDEV(G48:G53)", BOLD, PCT, KEY_FILL)
for col, w in zip("ABCDEFGHIJKLM", (24, 12, 20, 20, 14, 22, 16, 3, 3, 3, 18, 14, 14)): wb_.column_dimensions[col].width = w
wb_.row_dimensions[47].height = 30; wb_.freeze_panes = "A8"

# ============================================================ Forecast_Model
wf = wb.create_sheet("Forecast_Model")
put(wf, "A1", "Revenue forecast, January - June 2026: straight-line trend x seasonal index", TITLE)
put(wf, "A2", "Fitted on all 36 months. Blue = typed in. Green = linked from another sheet.", NOTE)
put(wf, "A3", "Error spread (from Backtest)", BOLD); put(wf, "B3", "=Backtest!G57", LINK, PCT)
put(wf, "A4", "z-score for roughly an 80% range", BOLD); put(wf, "B4", 1.28, INPUT, "0.00", KEY_FILL)
header(wf, 7, ["t", "Month", "Calendar month", "Revenue", "Trend", "Actual / trend"])
for i, r in enumerate(summ.itertuples(), R0):
    k = i - R0
    put(wf, f"A{i}", k, INPUT); put(wf, f"B{i}", r.month_start.to_pydatetime(), INPUT, "mmm yyyy")
    put(wf, f"C{i}", f"=MONTH(B{i})"); put(wf, f"D{i}", f"=Backtest!D{i}", LINK, MONEY)
    put(wf, f"E{i}", f"=$I$9+$I$8*A{i}", BASE, MONEY); put(wf, f"F{i}", f"=D{i}/E{i}", BASE, "0.000")
last = R0 + 35
put(wf, "H7", "Fit on all 36 months", BOLD, fill=HEAD_FILL); put(wf, "I7", "", fill=HEAD_FILL)
put(wf, "H8", "Slope (per month)"); put(wf, "I8", f"=SLOPE(D{R0}:D{last},A{R0}:A{last})", BASE, MONEY)
put(wf, "H9", "Intercept"); put(wf, "I9", f"=INTERCEPT(D{R0}:D{last},A{R0}:A{last})", BASE, MONEY)
header(wf, 12, ["Calendar month", "Average ratio", "Seasonal index"], col0=8)
for m in range(1, 13):
    r = 12 + m
    put(wf, f"H{r}", m, INPUT, align="center")
    put(wf, f"I{r}", f"=AVERAGEIF($C${R0}:$C${last},H{r},$F${R0}:$F${last})", BASE, IDX)
    put(wf, f"J{r}", f"=I{r}/AVERAGE($I$13:$I$24)", BASE, IDX)
header(wf, 47, ["t", "Month", "Calendar month", "Trend", "Seasonal index", "Forecast", "Low (80%)", "High (80%)", "Same month 2025", "Change vs 2025"])
for k in range(6):
    r = 48 + k
    put(wf, f"A{r}", f"=A{last}+{k+1}"); put(wf, f"B{r}", f"=EDATE(B{last},{k+1})", BASE, "mmm yyyy"); put(wf, f"C{r}", f"=MONTH(B{r})")
    put(wf, f"D{r}", f"=$I$9+$I$8*A{r}", BASE, MONEY); put(wf, f"E{r}", f"=INDEX($J$13:$J$24,C{r})", BASE, IDX)
    put(wf, f"F{r}", f"=D{r}*E{r}", BOLD, MONEY, KEY_FILL)
    put(wf, f"G{r}", f"=F{r}*(1-$B$4*$B$3)", BASE, MONEY); put(wf, f"H{r}", f"=F{r}*(1+$B$4*$B$3)", BASE, MONEY)
    put(wf, f"I{r}", f"=INDEX($D${R0}:$D${last},MATCH(EDATE(B{r},-12),$B${R0}:$B${last},0))", BASE, MONEY)
    put(wf, f"J{r}", f"=F{r}/I{r}-1", BASE, PCT)
put(wf, "A54", "HALF-YEAR TOTAL", BOLD, fill=TOT_FILL)
for col in "BCDE": put(wf, f"{col}54", "", fill=TOT_FILL)
for col in "FGHI": put(wf, f"{col}54", f"=SUM({col}48:{col}53)", BOLD, MONEY, TOT_FILL)
put(wf, "J54", "=F54/I54-1", BOLD, PCT, TOT_FILL)
for col, w in zip("ABCDEFGHIJ", (14, 12, 14, 14, 14, 14, 18, 14, 16, 16)): wf.column_dimensions[col].width = w
wf.row_dimensions[47].height = 30; wf.freeze_panes = "A8"
lc = LineChart(); lc.title = "Monthly revenue and straight-line trend"; lc.height, lc.width = 8.5, 17
lc.add_data(Reference(wf, min_col=4, min_row=7, max_row=last), titles_from_data=True); lc.add_data(Reference(wf, min_col=5, min_row=7, max_row=last), titles_from_data=True)
lc.set_categories(Reference(wf, min_col=2, min_row=R0, max_row=last)); lc.x_axis.number_format = "mmm yy"; lc.y_axis.number_format = "#,##0"
lc.y_axis.delete = False; lc.x_axis.delete = False
wf.add_chart(lc, "L26")

# ============================================================ About (first sheet)
wa = wb.create_sheet("About", 0)
put(wa, "A1", "Nile View Traders: budget vs actual and revenue forecast", TITLE)
put(wa, "A2", "Synthetic data created for portfolio purposes. All figures in the business's own currency units.", NOTE)
rows = [("Key results (all live formulas)", None, None),
        ("2025 operating cost budget", "=Budget_vs_Actual!B%d" % rt, MONEY), ("2025 operating cost actual", "=Budget_vs_Actual!C%d" % rt, MONEY),
        ("Over budget by", "=Budget_vs_Actual!D%d" % rt, MONEY), ("Over budget %", "=Budget_vs_Actual!E%d" % rt, PCT),
        ("Transport + Marketing share of the overspend", "=Budget_vs_Actual!F%d" % (rt + 2), PCT),
        ("Forecast revenue Jan-Jun 2026", "=Forecast_Model!F54", MONEY), ("Same six months in 2025", "=Forecast_Model!I54", MONEY),
        ("Forecast growth", "=Forecast_Model!J54", PCT), ("Backtest average error (method 4)", "=Backtest!F55", PCT)]
for i, (lab, f, fmt) in enumerate(rows, 4):
    put(wa, f"A{i}", lab, BOLD if f is None else BASE)
    if f: put(wa, f"B{i}", f, LINK, fmt)
put(wa, "A16", "Sheets", BOLD)
for i, t in enumerate(["Data_2025: the cleaned 2025 budget and actual figures for each cost line and month (inputs).",
                       "Budget_vs_Actual: one line per cost, with variance, variance %, share of the overspend and a status flag.",
                       "Monthly_Variance: the same variance for each month, plus a running total.",
                       "Backtest: the forecast method tested on Jul-Dec 2025, using only data up to Jun 2025.",
                       "Forecast_Model: the same method fitted on all 36 months, projected to Jun 2026."], 17):
    put(wa, f"A{i}", t)
put(wa, "A23", "Colour code", BOLD); put(wa, "A24", "Blue text = typed-in input", INPUT); put(wa, "A25", "Black text = formula", BASE)
put(wa, "A26", "Green text = pulled from another sheet", LINK); put(wa, "A27", "Yellow fill = an assumption you can change", BASE, fill=KEY_FILL)
put(wa, "A29", "Note: July 2023 was missing from the source accounts and is an estimate (see the README). It slightly affects the trend.", NOTE)
wa.column_dimensions["A"].width = 52; wa.column_dimensions["B"].width = 16
wb.save(ROOT / "excel/budget_vs_actual_and_forecast.xlsx")
print("saved")
