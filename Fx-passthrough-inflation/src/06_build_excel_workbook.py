"""Step 8 - build the Excel workbook (excel/passthrough_workbook.xlsx): the tidy dataset, the lag coefficients from R,
and a one-page sensitivity table a non-specialist can use by changing the yellow cells.

Python writes inputs and formulas only; Excel / LibreOffice calculates. Colour code: blue = input, black = formula,
green = pulled from another sheet, yellow fill = assumption you may change.
"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation
from config import PROCESSED, TABLES, EXCEL

d = pd.read_csv(PROCESSED / "analysis_dataset.csv")
coef = pd.read_csv(TABLES / "lag_coefficients.csv"); cum = pd.read_csv(TABLES / "cumulative_passthrough.csv"); rob = pd.read_csv(TABLES / "robustness.csv")
F = "Arial"; f_n, f_b = Font(name=F, size=10), Font(name=F, size=10, bold=True)
f_in, f_link = Font(name=F, size=10, color="0000FF"), Font(name=F, size=10, color="008000")
f_h = Font(name=F, size=10, bold=True, color="FFFFFF"); fill_h = PatternFill("solid", fgColor="0F4C5C"); fill_in = PatternFill("solid", fgColor="FFF2CC"); fill_s = PatternFill("solid", fgColor="E8F1F4")
N2, N3, PCT1 = "0.00;-0.00;0.00", "0.000;-0.000;0.000", "0.0%"
wb = Workbook()


def hdr(ws, row, labels, col=1):
    for i, t in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=t); c.font, c.fill = f_h, fill_h; c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def put(ws, ref, v, font=f_n, fmt=None, fill=None):
    c = ws[ref]; c.value = v; c.font = font
    if fmt: c.number_format = fmt
    if fill: c.fill = fill
    return c


# ------------------------------------------------------------------ README
ws = wb.active; ws.title = "README"
txt = [("How much of a weaker shilling reaches shop prices (simulated data)", Font(name=F, size=14, bold=True)), ("", f_n),
       ("What this workbook is: the tidy quarterly dataset, the distributed-lag estimates produced in R, and a one-page sensitivity table.", f_n),
       ("The estimates are NOT recomputed here (that needs a regression); they are pasted in as inputs from reports/tables/*.csv and everything downstream is formulas.", f_n), ("", f_n),
       ("Sheets", f_b), ("Sensitivity  - START HERE. Change the yellow cells (size of the depreciation, which model specification) and read the price effect by quarter.", f_n),
       ("Coefficients - lag coefficients, 95% intervals, running total and the share of the effect that has arrived by each quarter.", f_n),
       ("Robustness   - the pass-through estimate under 14 alternative specifications (feeds the dropdown on Sensitivity).", f_n),
       ("Data         - the tidy quarterly dataset; log-differences are recomputed with LN() as a check on the Python build.", f_n),
       ("Checks       - every status must read OK.", f_n), ("", f_n),
       ("Definitions", f_b), ("Depreciation = 100 x change in ln(UGX per USD). Positive = the shilling weakens.", f_n),
       ("Pass-through = percentage points added to the CPI price level, per 1% depreciation, summed over the quarter of the move and the next four.", f_n),
       ("Peak lag = the quarter with the biggest single effect.", f_n), ("", f_n),
       ("Colour code: blue text = input; black = formula; green = pulled from another sheet; yellow fill = an assumption you may change.", f_n),
       ("All data is simulated; the pass-through is built into the simulation, so these results demonstrate the method, not a finding about the real economy.", f_n)]
for i, (t, f) in enumerate(txt, 1): ws.cell(row=i, column=1, value=t).font = f
ws.column_dimensions["A"].width = 150

# ------------------------------------------------------------------ Data
wd = wb.create_sheet("Data"); n = len(d)
wd["A1"].value = "Quarterly dataset (levels are inputs; changes are formulas)"; wd["A1"].font = f_b
heads = ["Quarter", "UGX per USD (avg)", "CPI headline", "CPI core", "Brent USD", "US CPI", "Real GDP (UGX bn)", "Output gap %", "Policy rate %",
         "In estimation sample", "Depreciation %", "CPI inflation %", "Core inflation %", "Oil change %", "US inflation %",
         "Depreciation % (Python)", "CPI inflation % (Python)"]
hdr(wd, 3, heads)
for i, r in enumerate(d.itertuples(index=False), 4):
    vals = [r.quarter, r.usd_ugx_avg, r.cpi_headline, r.cpi_core, r.brent_usd, r.us_cpi, r.real_gdp, r.output_gap_pct, r.policy_rate, "Yes" if r.in_sample else "No"]
    for j, v in enumerate(vals, 1):
        c = wd.cell(row=i, column=j, value=round(float(v), 4) if j not in (1, 10) else v); c.font = f_in
    if i > 4:
        for col, src in zip("KLMNO", "BCDEF"): wd[f"{col}{i}"] = f"=100*LN({src}{i}/{src}{i - 1})"
        wd[f"P{i}"] = None if pd.isna(r.d_fx) else round(float(r.d_fx), 6); wd[f"Q{i}"] = None if pd.isna(r.dl_cpi) else round(float(r.dl_cpi), 6)
        wd[f"P{i}"].font = f_in; wd[f"Q{i}"].font = f_in
        for col in "KLMNO": wd[f"{col}{i}"].font = f_n; wd[f"{col}{i}"].number_format = N2
    for col in "BCDEFGHI": wd[f"{col}{i}"].number_format = "#,##0.00"
wd.freeze_panes = "B4"
for j in range(1, 18): wd.column_dimensions[L(j)].width = 13
wd.column_dimensions["A"].width = 10
last = 3 + n

# ------------------------------------------------------------------ Coefficients
wc = wb.create_sheet("Coefficients")
put(wc, "A1", "Distributed-lag estimates (from R, headline CPI, 28 quarters, Newey-West standard errors)", f_b)
hdr(wc, 4, ["Lag", "Timing", "Coefficient", "HAC std error", "95% low", "95% high", "Running total", "Share of total effect arrived"])
labels = ["same quarter", "+1 quarter", "+2 quarters", "+3 quarters", "+4 quarters"]
for k in range(5):
    r = 5 + k; row = coef.iloc[k]
    put(wc, f"A{r}", int(row.lag)); put(wc, f"B{r}", labels[k])
    for col, key in zip("CDEF", ("coef", "se", "ci_lo", "ci_hi")): put(wc, f"{col}{r}", round(float(row[key]), 6), f_in, N3)
    put(wc, f"G{r}", f"=SUM($C$5:C{r})", f_n, N3); put(wc, f"H{r}", f"=G{r}/$G$9", f_n, PCT1)
put(wc, "A11", "Cumulative pass-through (from R, with HAC interval)", f_b)
t = cum.iloc[-1]
for lab, key, r in (("Estimate", "cumulative", 12), ("Std error", "se", 13), ("95% low", "ci_lo", 14), ("95% high", "ci_hi", 15)):
    put(wc, f"A{r}", lab); put(wc, f"C{r}", round(float(t[key]), 6), f_in, N3)
put(wc, "A17", "Peak lag (quarter with the largest single effect)", f_b); put(wc, "C17", "=INDEX($A$5:$A$9,MATCH(MAX($C$5:$C$9),$C$5:$C$9,0))", f_n, "0")
put(wc, "A18", "Quarters until half the effect has arrived", f_b); put(wc, "C18", '=COUNTIF($H$5:$H$9,"<0.5")', f_n, "0")
wc.column_dimensions["A"].width = 44; wc.column_dimensions["B"].width = 14
for col in "CDEFGH": wc.column_dimensions[col].width = 15
ch = BarChart(); ch.type = "col"; ch.title = "Effect of a 1% depreciation on CPI, by quarter (pp)"; ch.height, ch.width = 7.5, 14
ch.add_data(Reference(wc, min_col=3, min_row=4, max_row=9), titles_from_data=True); ch.set_categories(Reference(wc, min_col=2, min_row=5, max_row=9)); ch.legend = None
wc.add_chart(ch, "J3")

# ------------------------------------------------------------------ Robustness
wr = wb.create_sheet("Robustness")
put(wr, "A1", "Cumulative pass-through under alternative specifications (from R; 95% HAC intervals)", f_b)
hdr(wr, 3, ["Specification", "Observations", "Lags", "Cumulative pass-through", "Std error", "95% low", "95% high", "Peak lag", "Note"])
for i, r in enumerate(rob.itertuples(index=False), 4):
    put(wr, f"A{i}", r.spec, f_in); put(wr, f"B{i}", int(r.n), f_in, "0"); put(wr, f"C{i}", int(r.lags), f_in, "0")
    for col, v in zip("DEFG", (r.cumulative, r.se, r.ci_lo, r.ci_hi)): put(wr, f"{col}{i}", round(float(v), 6), f_in, N3)
    put(wr, f"H{i}", int(r.peak_lag), f_in, "0"); put(wr, f"I{i}", "" if pd.isna(r.note) else r.note, f_in)
rl = 3 + len(rob)
put(wr, f"A{rl + 2}", "Range across the 14 specifications"); put(wr, f"D{rl + 2}", f"=MIN(D4:D{rl})", f_n, N3); put(wr, f"E{rl + 2}", f"=MAX(D4:D{rl})", f_n, N3)
put(wr, f"A{rl + 3}", "Range excluding the two no-control specifications"); put(wr, f"D{rl + 3}", f"=MIN(D4:D{rl - 5},D{rl - 2}:D{rl})", f_n, N3); put(wr, f"E{rl + 3}", f"=MAX(D4:D{rl - 5},D{rl - 2}:D{rl})", f_n, N3)
wr.column_dimensions["A"].width = 46
for col in "BCDEFGH": wr.column_dimensions[col].width = 13
wr.column_dimensions["I"].width = 36
bc = BarChart(); bc.type = "bar"; bc.title = "Cumulative pass-through by specification"; bc.height, bc.width = 9, 15; bc.legend = None
bc.add_data(Reference(wr, min_col=4, min_row=3, max_row=rl), titles_from_data=True); bc.set_categories(Reference(wr, min_col=1, min_row=4, max_row=rl)); wr.add_chart(bc, "K3")

# ------------------------------------------------------------------ Sensitivity
wsn = wb.create_sheet("Sensitivity")
put(wsn, "A1", "One-page sensitivity: what does a depreciation do to prices, and when?", Font(name=F, size=13, bold=True))
put(wsn, "A3", "Size of the depreciation (%)", f_b); put(wsn, "B3", 10, f_in, "0.0", fill_in)
put(wsn, "A4", "Model specification", f_b); put(wsn, "B4", rob.spec.iloc[0], f_in, fill=fill_in)
put(wsn, "A5", "Normal quarterly inflation (%, sample average)", f_b); put(wsn, "B5", f'=AVERAGEIF(Data!$J$4:$J${last},"Yes",Data!$L$4:$L${last})', f_link, N2)
put(wsn, "A6", "Price index before the shock", f_b); put(wsn, "B6", 100, f_in, "0.0", fill_in)
dv = DataValidation(type="list", formula1=f"=Robustness!$A$4:$A${rl}", allow_blank=False); wsn.add_data_validation(dv); dv.add("B4")
put(wsn, "D3", "Pass-through under the chosen specification", f_b)
put(wsn, "D4", "Central"); put(wsn, "E4", f"=INDEX(Robustness!$D$4:$D${rl},MATCH($B$4,Robustness!$A$4:$A${rl},0))", f_link, N3)
put(wsn, "D5", "Low (95% interval)"); put(wsn, "E5", f"=INDEX(Robustness!$F$4:$F${rl},MATCH($B$4,Robustness!$A$4:$A${rl},0))", f_link, N3)
put(wsn, "D6", "High (95% interval)"); put(wsn, "E6", f"=INDEX(Robustness!$G$4:$G${rl},MATCH($B$4,Robustness!$A$4:$A${rl},0))", f_link, N3)
put(wsn, "G3", "Timing shape: the baseline lag profile (share of the total effect landing in each quarter) is applied to the chosen pass-through.", Font(name=F, size=9, italic=True))

put(wsn, "A8", "A. Effect of the depreciation on the price level, by quarter after the shock", f_b)
hdr(wsn, 9, ["Quarter after shock", "Share of effect landing", "Extra inflation, central (pp)", "Cumulative price effect, central (pp)", "Cumulative, low (pp)", "Cumulative, high (pp)",
             "Price index, no shock", "Price index, with shock (central)"])
for h in range(6):
    r = 10 + h
    put(wsn, f"A{r}", h, f_n, "0")
    put(wsn, f"B{r}", f"=Coefficients!C{5 + h}/Coefficients!$G$9" if h < 5 else 0, f_link if h < 5 else f_n, PCT1)
    put(wsn, f"C{r}", f"=$B$3*$E$4*B{r}", f_n, N2)
    put(wsn, f"D{r}", f"=SUM($C$10:C{r})", f_n, N2)
    put(wsn, f"E{r}", f"=$B$3*$E$5*SUM($B$10:B{r})", f_n, N2); put(wsn, f"F{r}", f"=$B$3*$E$6*SUM($B$10:B{r})", f_n, N2)
    put(wsn, f"G{r}", f"=$B$6*(1+$B$5/100)^A{r}" if h else "=$B$6", f_n, "0.00")
    put(wsn, f"H{r}", f"=G{r}*(1+D{r}/100)", f_n, "0.00")
put(wsn, "A17", "Quarters until half the effect has arrived", f_b); put(wsn, "D17", '=COUNTIF(Coefficients!$H$5:$H$9,"<0.5")', f_n, "0")
put(wsn, "A18", "Biggest single quarter", f_b); put(wsn, "D18", "=INDEX($A$10:$A$14,MATCH(MAX($C$10:$C$14),$C$10:$C$14,0))", f_n, "0")
put(wsn, "A19", "Total price effect after a year, central (pp)", f_b); put(wsn, "D19", "=D14", f_n, N2)
put(wsn, "A20", "As a share of one year of normal inflation", f_b); put(wsn, "D20", "=D14/(4*$B$5)", f_n, PCT1)

put(wsn, "A22", "B. Price effect after a year (pp): size of the depreciation x pass-through assumption", f_b)
pts = [0.10, 0.20, 0.31, 0.40, 0.50]; shocks = [2, 5, 10, 15, 20]
put(wsn, "A23", "Depreciation (%) / pass-through", f_b)
for j, p in enumerate(pts): put(wsn, f"{L(2 + j)}23", p, f_in, "0.00", fill_in)
for i, s in enumerate(shocks):
    r = 24 + i; put(wsn, f"A{r}", s, f_in, "0", fill_in)
    for j in range(5): put(wsn, f"{L(2 + j)}{r}", f"=$A{r}*{L(2 + j)}$23", f_n, N2)

put(wsn, "A30", "How to read it", f_b)
for i, t in enumerate(["Table A uses the specification chosen in B4 and the size in B3. 'Low' and 'High' are the ends of its 95% interval, so they show how wide the uncertainty is.",
                       "Most of the effect arrives two to three quarters after the move: policy that waits to see prices rise will be late.",
                       "Table B is plain arithmetic (size x pass-through) so you can test any pass-through you believe, not only the estimated ones.",
                       "The estimate is imprecise (28 quarters). Use the range, not the point."], 31):
    put(wsn, f"A{i}", t, Font(name=F, size=9))
wsn.column_dimensions["A"].width = 48
for col in "BCDEFGH": wsn.column_dimensions[col].width = 17
lc = LineChart(); lc.title = "Cumulative price effect (pp) by quarter after the shock"; lc.height, lc.width = 7.5, 15
lc.add_data(Reference(wsn, min_col=4, max_col=6, min_row=9, max_row=15), titles_from_data=True); lc.set_categories(Reference(wsn, min_col=1, min_row=10, max_row=15)); wsn.add_chart(lc, "J8")

# ------------------------------------------------------------------ Checks
wk = wb.create_sheet("Checks"); put(wk, "A1", "Checks (every status must read OK)", f_b)
hdr(wk, 3, ["Check", "Workbook", "Reference", "Difference", "Status"])
chk = [("Sum of lag coefficients = cumulative pass-through from R", "=SUM(Coefficients!C5:C9)", "=Coefficients!C12", 1e-5),
       ("Share of effect arrived after the last lag = 100%", "=Coefficients!H9", 1, 1e-9),
       ("Depreciation: LN() formulas vs Python build (sum of absolute differences)", f"=SUMPRODUCT(ABS(Data!K5:K{last}-Data!P5:P{last}))", 0, 1e-3),
       ("Inflation: LN() formulas vs Python build (sum of absolute differences)", f"=SUMPRODUCT(ABS(Data!L5:L{last}-Data!Q5:Q{last}))", 0, 1e-3),
       ("Quarters in the estimation sample", f'=COUNTIF(Data!J4:J{last},"Yes")', 28, 0),
       ("Sensitivity: cumulative effect after a year = shock x pass-through (baseline spec, shock 10)", "=Sensitivity!D14", "=Sensitivity!B3*Sensitivity!E4", 1e-9),
       ("Peak lag on Coefficients = 2", "=Coefficients!C17", 2, 0)]
for i, (nm, a, b, tol) in enumerate(chk, 4):
    put(wk, f"A{i}", nm); put(wk, f"B{i}", a, f_n, "0.0000"); put(wk, f"C{i}", b, f_n, "0.0000"); put(wk, f"D{i}", f"=B{i}-C{i}", f_n, "0.000000")
    put(wk, f"E{i}", f'=IF(ABS(D{i})<={tol},"OK","CHECK")', f_n)
put(wk, "A13", "The sensitivity check holds only while the dropdown is on the baseline specification and the size is as shipped; change B3/B4 and it will read CHECK by design.", Font(name=F, size=9, italic=True))
wk.column_dimensions["A"].width = 84
for col in "BCDE": wk.column_dimensions[col].width = 15
wb._sheets = [wb[s] for s in ["README", "Sensitivity", "Coefficients", "Robustness", "Data", "Checks"]]
wb.save(EXCEL / "passthrough_workbook.xlsx"); print("saved", EXCEL / "passthrough_workbook.xlsx")
