"""
Step 4 - Build the Excel workbook: stock position with live formulas.

Reads  : data/clean/*.csv, data/output/*.csv
Writes : excel/inventory_reorder_workbook.xlsx
Blue cells are typed-in inputs (stock, sales, costs, the settings). Everything else is a formula, so if you change
the "minimum days" setting the status, the counts, the priority list and the charts all update.
Run:  python python/04_build_excel_workbook.py   (then open once in Excel, or run the LibreOffice line in the README, so the results are saved)
"""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter as L

ROOT = Path(__file__).resolve().parent.parent
pos = pd.read_csv(ROOT / "data/output/stock_position.csv")
prod = pd.read_csv(ROOT / "data/clean/products_clean.csv").set_index("product_code")
cat = pd.read_csv(ROOT / "data/output/category_cover.csv")
mon = pd.read_csv(ROOT / "data/output/monthly_stock.csv")
shr = pd.read_csv(ROOT / "data/output/shrinkage_by_category_reason.csv")
(ROOT / "excel").mkdir(exist_ok=True)

F = "Arial"
BASE, BOLD = Font(name=F, size=10), Font(name=F, size=10, bold=True)
INPUT = Font(name=F, size=10, color="0000FF")
TITLE, NOTE = Font(name=F, size=14, bold=True), Font(name=F, size=9, italic=True, color="5B6B82")
HEAD = PatternFill("solid", fgColor="EAF0F7"); KEY = PatternFill("solid", fgColor="FFFF00")
THIN = Border(bottom=Side(style="thin", color="B8C4D4"))
MONEY, PCT, D1 = '#,##0;(#,##0);"-"', '0.0%', '#,##0.0'

def put(ws, ref, v, font=BASE, fmt=None, fill=None):
    c = ws[ref]; c.value = v; c.font = font
    if fmt: c.number_format = fmt
    if fill: c.fill = fill
    return c
def head(ws, row, labels, col0=1):
    for j, t in enumerate(labels):
        c = ws.cell(row, col0 + j, t); c.font = BOLD; c.fill = HEAD; c.border = THIN
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

wb = Workbook()

# ------------------------------------------------------------------ Settings
st = wb.active; st.title = "Settings"
put(st, "A1", "Settings: change a blue cell and the whole workbook updates", TITLE)
rows = [("Minimum days of cover (reorder level)", 14, "A product with less cover than this needs ordering"),
        ("Overstock above (days of cover)", 35, "More cover than this = holding more than needed"),
        ("Target cover when ordering (days)", 21, "Order enough to reach this, capped by shelf life"),
        ("Safety factor Z", 1.65, "1.65 = about 95% chance of not running out during the lead time"),
        ("Sales window (days)", 90, "Average daily sales = units sold in this window / this number"),
        ("Shelf-life cap on target cover", 0.8, "Never order more than 80% of the product's shelf life")]
for i, (a, b, c) in enumerate(rows, 3):
    put(st, f"A{i}", a); put(st, f"B{i}", b, INPUT, fill=KEY if i == 3 else None); put(st, f"C{i}", c, NOTE)
put(st, "A10", "As-of date: 31 Dec 2025. Sales window = 3 Oct to 31 Dec 2025.", NOTE)
st.column_dimensions["A"].width = 40; st.column_dimensions["B"].width = 10; st.column_dimensions["C"].width = 70
MINC, OVRC, TGTC, ZC, WINC, CAPC = ("Settings!$B$3", "Settings!$B$4", "Settings!$B$5", "Settings!$B$6", "Settings!$B$7", "Settings!$B$8")

# ------------------------------------------------------------------ Stock_Position
sp = wb.create_sheet("Stock_Position")
cols = ["Product code", "Product", "Category", "Supplier", "Lead time (days)", "Pack size", "Unit cost", "Shelf life (days)", "Stock on hand",
        "Units sold (90 days)", "Std dev of daily sales", "Avg daily sales", "Days of cover", "Status", "Safety stock", "Reorder point (lead time)",
        "Stock value", "At or below reorder point?", "Runs out before delivery?", "Suggested order (units)", "Order cost", "Excess units", "Excess value", "Urgency rank"]
head(sp, 1, cols); sp.row_dimensions[1].height = 42
N = len(pos); R0, R1 = 2, N + 1
rng = lambda col: f"${col}${R0}:${col}${R1}"
for i, r in enumerate(pos.itertuples(), 2):
    shelf = int(prod.shelf_life_days[r.product_code])
    vals = [r.product_code, r.product_name, r.category, r.supplier_name, int(r.lead_time_days), int(r.pack_size), int(r.unit_cost), shelf,
            int(r.current_stock), int(r.units_sold_90d), float(r.std_daily_sales)]
    for j, v in enumerate(vals, 1):
        c = sp.cell(i, j, v); c.font = INPUT if j >= 5 else BASE
    f = {12: f"=J{i}/{WINC}",
         13: f'=IF(L{i}=0,"",ROUND(I{i}/L{i},1))',
         14: f'=IF(L{i}=0,"No recent sales",IF(M{i}<{MINC},"Below minimum",IF(M{i}>{OVRC},"Overstocked","OK")))',
         15: f"=ROUNDUP({ZC}*K{i}*SQRT(E{i}),0)",
         16: f"=ROUNDUP(L{i}*E{i}+O{i},0)",
         17: f"=I{i}*G{i}",
         18: f'=IF(AND(L{i}>0,I{i}<=P{i}),"Yes","No")',
         19: f'=IF(AND(N{i}="Below minimum",M{i}<E{i}),"Yes","No")',
         20: f'=IF(N{i}="Below minimum",CEILING(MAX(0,MIN({TGTC},{CAPC}*H{i})*L{i}-I{i}),F{i}),0)',
         21: f"=T{i}*G{i}",
         22: f'=IF(N{i}="Overstocked",ROUNDDOWN(I{i}-{OVRC}*L{i},0),0)',
         23: f"=V{i}*G{i}",
         24: f'=IF(N{i}="Below minimum",COUNTIFS({rng("N")},"Below minimum",{rng("M")},"<"&M{i})+COUNTIFS($N$2:N{i},"Below minimum",$M$2:M{i},M{i}),"")'}
    for j, v in f.items(): sp.cell(i, j, v).font = BASE
    for j, fmt in {7: MONEY, 12: D1, 13: D1, 17: MONEY, 21: MONEY, 23: MONEY, 11: "0.00", 9: "#,##0", 10: "#,##0"}.items(): sp.cell(i, j).number_format = fmt
for j, w in enumerate([11, 34, 18, 24, 9, 8, 10, 9, 10, 10, 10, 10, 9, 15, 9, 11, 14, 11, 11, 11, 13, 10, 13, 9], 1): sp.column_dimensions[L(j)].width = w
sp.freeze_panes = "C2"; sp.auto_filter.ref = f"A1:X{R1}"
red, amber = PatternFill("solid", bgColor="F4CCCC"), PatternFill("solid", bgColor="FFF2CC")
sp.conditional_formatting.add(f"N2:N{R1}", CellIsRule(operator="equal", formula=['"Below minimum"'], fill=red, font=Font(name=F, color="9C0006", bold=True)))
sp.conditional_formatting.add(f"N2:N{R1}", CellIsRule(operator="equal", formula=['"Overstocked"'], fill=amber, font=Font(name=F, color="7F6000")))

# ------------------------------------------------------------------ Category_Cover
cc = wb.create_sheet("Category_Cover")
put(cc, "A1", "Days of cover by category", TITLE)
put(cc, "A2", "Cover for a category = total stock / total daily sales of all its products (not an average of averages).", NOTE)
head(cc, 4, ["Category", "Products", "Stock units", "Avg daily sales", "Days of cover", "Below minimum", "Overstocked", "Stock value", "Excess value", "Minimum line"])
cats = cat.category.tolist()
SPN = lambda col: f"Stock_Position!${col}$2:${col}${R1}"
for i, c_ in enumerate(cats, 5):
    put(cc, f"A{i}", c_)
    put(cc, f"B{i}", f"=COUNTIF({SPN('C')},A{i})")
    put(cc, f"C{i}", f"=SUMIF({SPN('C')},A{i},{SPN('I')})", fmt="#,##0")
    put(cc, f"D{i}", f"=SUMIF({SPN('C')},A{i},{SPN('L')})", fmt=D1)
    put(cc, f"E{i}", f"=ROUND(C{i}/D{i},1)", fmt=D1)
    put(cc, f"F{i}", f'=COUNTIFS({SPN("C")},A{i},{SPN("N")},"Below minimum")')
    put(cc, f"G{i}", f'=COUNTIFS({SPN("C")},A{i},{SPN("N")},"Overstocked")')
    put(cc, f"H{i}", f"=SUMIF({SPN('C')},A{i},{SPN('Q')})", fmt=MONEY)
    put(cc, f"I{i}", f"=SUMIF({SPN('C')},A{i},{SPN('W')})", fmt=MONEY)
    put(cc, f"J{i}", f"={MINC}")
e = 4 + len(cats); t = e + 1
put(cc, f"A{t}", "TOTAL", BOLD)
for col, fm in zip("BCDFGHI", ["", "#,##0", D1, "", "", MONEY, MONEY]): put(cc, f"{col}{t}", f"=SUM({col}5:{col}{e})", BOLD, fm or None)
put(cc, f"E{t}", f"=ROUND(C{t}/D{t},1)", BOLD, D1)
for col, w in zip("ABCDEFGHIJ", [22, 10, 12, 14, 12, 14, 12, 16, 14, 12]): cc.column_dimensions[col].width = w
ch = BarChart(); ch.type = "bar"; ch.title = "Days of cover by category"; ch.style = 10
ch.add_data(Reference(cc, min_col=5, min_row=4, max_row=e), titles_from_data=True); ch.set_categories(Reference(cc, min_col=1, min_row=5, max_row=e))
ch.legend = None; ch.height, ch.width = 9, 18; ch.y_axis.title = "days"; ch.y_axis.delete = False; ch.x_axis.delete = False
cc.add_chart(ch, "A19")

# ------------------------------------------------------------------ Priority_List (updates with the settings)
pl = wb.create_sheet("Priority_List")
put(pl, "A1", "Products to order now, lowest cover first", TITLE)
put(pl, "A2", "Built with formulas from the Urgency rank column on Stock_Position. Change the minimum on Settings and this list changes.", NOTE)
head(pl, 4, ["Rank", "Product code", "Product", "Category", "Supplier", "Lead time", "Stock", "Avg daily sales", "Days of cover", "Action", "Order (units)", "Order cost"])
M = lambda col, i: f'=IFERROR(INDEX({SPN(col)},MATCH($A{i},{SPN("X")},0)),"")'
for k in range(1, 61):
    i = 4 + k
    put(pl, f"A{i}", k)
    for col, src in zip("BCDEFGHI", "ABCDEIL"[:0] or ["A", "B", "C", "D", "E", "I", "L", "M"]): put(pl, f"{col}{i}", M(src, i))
    put(pl, f"J{i}", f'=IF(I{i}="","",IF(I{i}<F{i},"Runs out before delivery","Order now"))')
    put(pl, f"K{i}", M("T", i), fmt="#,##0"); put(pl, f"L{i}", M("U", i), fmt=MONEY)
    pl[f"H{i}"].number_format = D1
put(pl, "K3", "Total order cost to reach target cover:", BOLD); put(pl, "L3", "=SUM(L5:L64)", BOLD, MONEY)
for col, w in zip("ABCDEFGHIJKL", [6, 11, 34, 18, 24, 9, 9, 11, 10, 24, 11, 14]): pl.column_dimensions[col].width = w
pl.conditional_formatting.add("J5:J64", CellIsRule(operator="equal", formula=['"Runs out before delivery"'], fill=red, font=Font(name=F, color="9C0006", bold=True)))
pl.freeze_panes = "A5"

# ------------------------------------------------------------------ Summary
sm = wb.create_sheet("Summary", 0)
put(sm, "A1", "Inventory summary: Green Valley Grocers, as of 31 Dec 2025 (synthetic data)", TITLE)
items = [("Products", f"=COUNTA({SPN('A')})", "#,##0"),
         ("Below minimum days of cover", f'=COUNTIF({SPN("N")},"Below minimum")', "#,##0"),
         ("...as a share of all products", "=B5/B4", PCT),
         ("Of those, dairy", f'=COUNTIFS({SPN("N")},"Below minimum",{SPN("C")},"Dairy & Eggs")', "#,##0"),
         ("Will run out before a new order could arrive", f'=COUNTIF({SPN("S")},"Yes")', "#,##0"),
         ("At or below the lead-time reorder point", f'=COUNTIF({SPN("R")},"Yes")', "#,##0"),
         ("Dairy & Eggs days of cover", '=INDEX(Category_Cover!E5:E14,MATCH("Dairy & Eggs",Category_Cover!A5:A14,0))', D1),
         ("Drinks days of cover", '=INDEX(Category_Cover!E5:E14,MATCH("Drinks",Category_Cover!A5:A14,0))', D1),
         ("Grains & Cereals days of cover", '=INDEX(Category_Cover!E5:E14,MATCH("Grains & Cereals",Category_Cover!A5:A14,0))', D1),
         ("Total stock value (at cost, UGX)", f"=SUM({SPN('Q')})", MONEY),
         ("Overstocked products", f'=COUNTIF({SPN("N")},"Overstocked")', "#,##0"),
         ("Cash tied up above the overstock limit (UGX)", f"=SUM({SPN('W')})", MONEY),
         ("Cost to bring below-minimum products to target cover (UGX)", f"=SUM({SPN('U')})", MONEY)]
for i, (a, f_, fm) in enumerate(items, 4): put(sm, f"A{i}", a); put(sm, f"B{i}", f_, BOLD, fm)
sm.column_dimensions["A"].width = 58; sm.column_dimensions["B"].width = 18
put(sm, "A19", "Sheets", BOLD)
for i, t_ in enumerate(["Settings: the numbers you can change", "Stock_Position: one row per product, all the calculations",
                        "Category_Cover: cover by category with a chart", "Priority_List: what to order now, lowest cover first",
                        "Monthly_Stock: stock value, cost of goods sold and turnover", "Shrinkage: write-offs by category and reason (typed-in results from SQL)",
                        "Colour code: blue = typed-in input, black = formula"], 20):
    put(sm, f"A{i}", t_, NOTE)

# ------------------------------------------------------------------ Monthly_Stock
ms = wb.create_sheet("Monthly_Stock")
put(ms, "A1", "Month-end stock value and turnover", TITLE)
head(ms, 3, ["Month", "Stock value at month end", "Cost of goods sold", "Units received", "Units sold"])
for i, r in enumerate(mon.itertuples(), 4):
    put(ms, f"A{i}", r.month_start[:7], INPUT); put(ms, f"B{i}", float(r.stock_value_month_end), INPUT, MONEY); put(ms, f"C{i}", float(r.cogs), INPUT, MONEY)
    put(ms, f"D{i}", int(r.units_received), INPUT, "#,##0"); put(ms, f"E{i}", int(r.units_sold), INPUT, "#,##0")
put(ms, "A17", "Year / average", BOLD); put(ms, "B17", "=AVERAGE(B4:B15)", BOLD, MONEY); put(ms, "C17", "=SUM(C4:C15)", BOLD, MONEY)
put(ms, "A19", "Stock turnover (times a year)", BOLD); put(ms, "B19", "=C17/B17", BOLD, "0.00")
put(ms, "A20", "Days of inventory", BOLD); put(ms, "B20", "=365/B19", BOLD, "0")
put(ms, "A22", "Turnover = cost of goods sold / average stock value. Days of inventory = 365 / turnover.", NOTE)
for col, w in zip("ABCDE", [28, 24, 20, 14, 12]): ms.column_dimensions[col].width = w

# ------------------------------------------------------------------ Shrinkage
sh = wb.create_sheet("Shrinkage")
put(sh, "A1", "Stock written off (valued at cost)", TITLE)
reasons = ["Expiry", "Damage", "Missing", "Count correction", "Unspecified"]
head(sh, 3, ["Category"] + reasons + ["Total loss", "Share of all losses"])
piv = shr.pivot_table(index="category", columns="reason", values="loss_value", aggfunc="sum", fill_value=0).reindex(columns=reasons, fill_value=0)
piv = piv.loc[piv.sum(axis=1).sort_values(ascending=False).index]
n_c = len(piv)
for i, (c_, r) in enumerate(piv.iterrows(), 4):
    put(sh, f"A{i}", c_)
    for j, rs in enumerate(reasons): put(sh, f"{L(2 + j)}{i}", float(r[rs]), INPUT, MONEY)
    put(sh, f"G{i}", f"=SUM(B{i}:F{i})", fmt=MONEY); put(sh, f"H{i}", f"=G{i}/$G${4 + n_c}", fmt=PCT)
tr = 4 + n_c; put(sh, f"A{tr}", "TOTAL", BOLD)
for j in range(2, 8): put(sh, f"{L(j)}{tr}", f"=SUM({L(j)}4:{L(j)}{tr - 1})", BOLD, MONEY)
put(sh, f"A{tr + 2}", "Write-offs as % of cost of goods sold", BOLD); put(sh, f"G{tr + 2}", f"=G{tr}/Monthly_Stock!C17", BOLD, "0.00%")
for col, w in zip("ABCDEFGH", [22, 14, 14, 14, 16, 14, 14, 16]): sh.column_dimensions[col].width = w

wb.save(ROOT / "excel/inventory_reorder_workbook.xlsx")
print("saved")
