"""
Step 2 - Clean and reconcile the stock records.

Reads  : data/raw/product_master.xlsx, data/raw/suppliers.csv, data/raw/stock_movements_raw.csv
Writes : data/clean/products_clean.csv, suppliers_clean.csv, stock_movements_clean.csv, unmatched_movements.csv
         docs/cleaning_log.csv  (one line per problem found: what, how many rows, what I did)

Rules I follow: raw files are never edited; every fix is counted in the log; the script stops (assert)
if a result looks wrong.
Run:  python python/02_clean_data.py
"""
import difflib, re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW, CLEAN, DOCS = ROOT / "data" / "raw", ROOT / "data" / "clean", ROOT / "docs"
CLEAN.mkdir(parents=True, exist_ok=True)
LOG = []
def log(step, issue, n, action): LOG.append(dict(step=step, issue=issue, rows_affected=int(n), action=action))
alnum = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())

# ================================================================== A. SUPPLIERS
sup = pd.read_csv(RAW / "suppliers.csv")
sup.columns = ["supplier_id", "supplier_name", "city", "lead_time_days", "payment_terms_days", "delivery_days"]
sup.to_csv(CLEAN / "suppliers_clean.csv", index=False)

# ================================================================== B. PRODUCT LIST (Excel)
# header is on row 4 (two title lines and a blank row above it); a total line sits at the bottom
m = pd.read_excel(RAW / "product_master.xlsx", sheet_name="Products", header=3, dtype=object)
m.columns = ["product_code", "product_name", "category", "pack_size", "unit_cost", "unit_price", "supplier", "shelf_life_days"]
log("B1 Layout", "Title rows above the header and a total line below the data", 4, "Read from row 4 and dropped the rows that are not products")
m = m[m.product_code.notna() & (m.product_code.astype(str).str.upper() != "TOTAL ITEMS")].copy()
m["product_name"] = m.product_name.astype(str)

# codes and duplicates
raw_code = m.product_code.astype(str)
m["product_code"] = raw_code.str.strip().str.upper()
n_dup = m.duplicated("product_code").sum()
log("B2 Codes", "Products listed twice (code in lowercase/with a trailing space, name in capitals)", n_dup,
    "Treated them as one product; kept one row (cost chosen later, see B7)")

# pack size
def pack(x):
    d = re.findall(r"\d+", str(x)); return int(d[0]) if d else 1
text_pack = m.pack_size.map(lambda x: isinstance(x, str) and not str(x).strip().isdigit()).sum()
m["pack_size"] = m.pack_size.map(pack)
log("B3 Numbers", "Pack size written as text ('x12', '12pcs', 'Box of 12')", text_pack, "Kept the number: units per carton")

# costs and prices
def money(x):
    if x is None or (isinstance(x, float) and np.isnan(x)): return np.nan
    s = re.sub(r"[^0-9.]", "", str(x)); return float(s) if s else np.nan
text_cost = m.unit_cost.map(lambda x: isinstance(x, str)).sum()
m["unit_cost"] = m.unit_cost.map(money); m["unit_price"] = m.unit_price.map(money)
log("B3 Numbers", "Unit cost written as text ('UGX 3,200', '3,200/=')", text_cost, "Removed words, commas and symbols")
swapped = m.unit_price < m.unit_cost
m.loc[swapped, ["unit_cost", "unit_price"]] = m.loc[swapped, ["unit_price", "unit_cost"]].values
log("B4 Checks", "Selling price lower than cost (cost and price typed in the wrong columns)", swapped.sum(), "Swapped them back")

# categories
CATS = {"dairyeggs": "Dairy & Eggs", "dairy": "Dairy & Eggs", "dairyandeggs": "Dairy & Eggs",
        "drinks": "Drinks", "drinksbeverages": "Drinks", "drinksandbeverages": "Drinks", "beverages": "Drinks",
        "grainscereals": "Grains & Cereals", "grains": "Grains & Cereals", "cereals": "Grains & Cereals", "grainsandcereals": "Grains & Cereals",
        "cookingessentials": "Cooking Essentials", "cooking": "Cooking Essentials",
        "cannedpackaged": "Canned & Packaged", "canned": "Canned & Packaged", "cannedandpackaged": "Canned & Packaged", "packagedfoods": "Canned & Packaged",
        "snacksbiscuits": "Snacks & Biscuits", "snacks": "Snacks & Biscuits", "biscuits": "Snacks & Biscuits", "snacksandbiscuits": "Snacks & Biscuits",
        "breakfastfoods": "Breakfast Foods", "breakfast": "Breakfast Foods",
        "household": "Household", "personalcare": "Personal Care",
        "babyhealth": "Baby & Health", "babyandhealth": "Baby & Health"}
std_cats = set(CATS.values())
c0 = m.category.copy(); m["category"] = m.category.map(lambda x: CATS[alnum(x)])
log("B5 Labels", "Category spelled in different ways ('Dairy', 'House hold', 'Breakfast' ...)", (c0 != m.category).sum(), "Mapped to the 10 standard categories")

# suppliers: match the typed name to the supplier table
SUP_ALIAS = {"kccwholesale": 11}
def sup_key(s):
    k = alnum(str(s).replace("&", " and ")); return re.sub(r"(ltd|limited)$", "", k)
keys = {sup_key(n): i for i, n in zip(sup.supplier_id, sup.supplier_name)}
exact, fuzzy = 0, 0
def match_sup(s):
    global exact, fuzzy
    k = sup_key(s)
    if k in keys: exact += 1; return keys[k]
    if k in SUP_ALIAS: fuzzy += 1; return SUP_ALIAS[k]
    best = difflib.get_close_matches(k, list(keys), n=1, cutoff=0.7)
    assert best, f"no supplier match for {s}"
    fuzzy += 1; return keys[best[0]]
m["supplier_id"] = m.supplier.map(match_sup)
off = (m.supplier.astype(str) != m.supplier_id.map(dict(zip(sup.supplier_id, sup.supplier_name)))).sum()
log("B6 Suppliers", "Supplier typed in different ways ('Fresh Dairies', 'FRESH DAIRIES LTD.', 'KCC Wholesale')", off,
    f"Matched to supplier_id: {exact} exactly after tidying, {fuzzy} by closest-name match (difflib), 1 by alias")
m = m.drop(columns="supplier")

# shelf life gaps
sl_missing = m.shelf_life_days.isna()
m["shelf_life_days"] = pd.to_numeric(m.shelf_life_days)
m["shelf_life_days"] = m.shelf_life_days.fillna(m.groupby("category").shelf_life_days.transform("median"))
log("B7 Gaps", "Shelf life blank", sl_missing.sum(), "Filled with the median for the category")

# ================================================================== C. STOCK MOVEMENTS
mv = pd.read_csv(RAW / "stock_movements_raw.csv", dtype=str, keep_default_na=False)
mv.columns = ["movement_id", "date", "code_raw", "description", "type_raw", "qty", "uom", "unit_cost", "ref", "notes"]
log("C1 Load", "Raw movement rows loaded", len(mv), "Read every column as text")
for c in mv.columns: mv[c] = mv[c].str.strip()

dup = mv.duplicated("movement_id", keep="first")
assert (mv[mv.movement_id.isin(mv[dup].movement_id)].drop_duplicates().groupby("movement_id").size() == 1).all()
log("C2 Duplicates", "Rows exported twice (same movement ID, identical content)", dup.sum(), "Kept one copy of each")
mv = mv[~dup].copy()

# ---- dates
def pdate(s):
    s = s.strip()
    if re.fullmatch(r"\d{5}", s): return pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(s)), "excel serial"
    for fmt, nm in (("%Y-%m-%d %H:%M", "iso + time"), ("%Y-%m-%d", "iso"), ("%d/%m/%Y", "dd/mm/yyyy"), ("%d-%b-%y", "d-Mon-yy")):
        try: return pd.to_datetime(s, format=fmt), nm
        except ValueError: pass
    return pd.NaT, "unparsed"
pr = mv.date.map(pdate); mv["movement_date"] = pr.map(lambda x: x[0]).dt.normalize()
for f, n in pr.map(lambda x: x[1]).value_counts().items():
    if f != "iso": log("C3 Dates", f"Dates written as {f}", n, "Converted to a real date" + (" (slashes = day/month)" if f == "dd/mm/yyyy" else ""))
assert mv.movement_date.notna().all()
bad_year = mv.movement_date.dt.year != 2025
mv.loc[bad_year, "movement_date"] = mv.loc[bad_year, "movement_date"].map(lambda d: d.replace(year=2025))
log("C3 Dates", "Year typed as 2052", bad_year.sum(), "Set to 2025 (all other rows are 2025; month and day were checked against neighbouring IDs)")
ordered = mv[mv.movement_id.str.startswith("MV")].sort_values("movement_id")
assert ordered.movement_date.is_monotonic_increasing, "movement IDs and dates disagree"

# ---- movement type
TYPES = {"sale": "Sale", "sales": "Sale", "pos sale": "Sale", "sold": "Sale", "receipt": "Receipt", "received": "Receipt", "grn": "Receipt",
         "goods in": "Receipt", "adj": "Adjustment", "adjustment": "Adjustment", "stock adj": "Adjustment",
         "opening": "Opening", "opening bal": "Opening", "b/f": "Opening"}
t0 = mv.type_raw.copy(); mv["movement_type"] = mv.type_raw.str.lower().map(TYPES)
assert mv.movement_type.notna().all()
log("C4 Labels", "Movement type spelled in different ways ('POS Sale', 'GRN', 'B/F' ...)", (t0 != mv.movement_type).sum(), "Mapped to Opening / Receipt / Sale / Adjustment")

# ---- match every row to a product
by_code = {alnum(c): c for c in m.product_code.unique()}
by_name = {alnum(n): c for c, n in zip(m.product_code, m.product_name)}
old = pd.read_excel(RAW / "product_master.xlsx", sheet_name="Old Codes", dtype=str)
old_map = {alnum(o): n.strip().upper() for o, n in zip(old["Old Code"], old["New Code"])}
how = []
def resolve(code, desc):
    k = alnum(code)
    if code.upper() in set(by_code.values()): return code.upper(), "exact code"
    if k in by_code: return by_code[k], "code in lowercase / spaces / missing hyphen"
    if k in old_map: return old_map[k], "old (pre-March) code"
    k2 = k[:3] + k[3:].replace("o", "0").replace("l", "1")
    if k2 in by_code: return by_code[k2], "letter O typed for zero"
    if not code or k == "" : 
        nk = alnum(desc)
        return (by_name[nk], "blank code, matched by description") if nk in by_name else (None, "unmatched")
    nk = alnum(desc)
    return (by_name[nk], "unknown code, matched by description") if nk in by_name else (None, "unmatched")
res = [resolve(c, d) for c, d in zip(mv.code_raw, mv.description)]
mv["product_code"] = [r[0] for r in res]; mv["match_how"] = [r[1] for r in res]
for h, n in mv.match_how.value_counts().items():
    if h != "exact code": log("C5 Products", f"Product code: {h}", n, "Resolved to the product list code" if h != "unmatched" else "Moved to unmatched_movements.csv")
# sanity: where both code and description are present, they should agree on the product
chk = mv[mv.product_code.notna() & (mv.code_raw != "")]
disagree = (chk.description.map(alnum) != chk.product_code.map(dict(zip(m.product_code, m.product_name.map(alnum))))).sum()
log("C5 Products", "Description disagrees with the product the code resolved to", disagree, "None: codes and descriptions agree (check passed)")
assert disagree == 0
unm = mv[mv.product_code.isna()]
unm.to_csv(CLEAN / "unmatched_movements.csv", index=False)
mv = mv[mv.product_code.notna()].copy()

# ---- quantity, sign and unit of measure
mv["qty"] = pd.to_numeric(mv.qty)
packs = m.drop_duplicates("product_code").set_index("product_code").pack_size
is_ctn = mv.uom.str.lower().str.startswith("c")
mv["qty_units"] = mv.qty * np.where(is_ctn, mv.product_code.map(packs), 1)
log("C6 Units", "Receipts counted in cartons instead of units", is_ctn.sum(), "Multiplied by the pack size from the product list")
neg_sales = ((mv.movement_type == "Sale") & (mv.qty < 0)).sum()
sign = np.where(mv.movement_type == "Sale", -1, 1)
mv["qty_units"] = np.where(mv.movement_type == "Adjustment", mv.qty_units, sign * mv.qty_units.abs())
log("C6 Units", "Sales written as negative numbers (old till) as well as positive", neg_sales, "Sales stored as negative stock movements, receipts as positive; adjustments keep their own sign")
mv["qty_units"] = mv.qty_units.astype(int)

# ---- unit cost per unit
uc = pd.to_numeric(mv.unit_cost.replace("", np.nan))
uc = uc / np.where(is_ctn, mv.product_code.map(packs), 1)
rec_cost = uc[mv.movement_type == "Receipt"].groupby(mv.product_code).median()
blank_cost = mv.movement_type.isin(["Receipt"]) & uc.isna()
uc = uc.fillna(mv.product_code.map(rec_cost))
log("C7 Gaps", "Receipt with no unit cost", blank_cost.sum(), "Filled with that product's median receipt cost")
mv["unit_cost"] = uc.round(0)
# ---- reasons for adjustments
def reason(n, t):
    if t != "Adjustment": return ""
    n = n.lower()
    if "expir" in n: return "Expiry"
    if re.search(r"damag|broke|breakage", n): return "Damage"
    if re.search(r"missing|not found", n): return "Missing"
    if "count" in n: return "Count correction"
    return "Unspecified"
mv["reason"] = [reason(n, t) for n, t in zip(mv.notes, mv.movement_type)]
adj = mv.movement_type == "Adjustment"
log("C8 Labels", "Adjustment notes typed freely ('expired - dumped', 'breakage', 'count corr.')", adj.sum(), "Grouped into Expiry / Damage / Missing / Count correction / Unspecified")

# ================================================================== D. FINISH THE PRODUCT LIST (needs receipt costs)
cost_ref = rec_cost.round(0)
rows = []
for code, g in m.groupby("product_code", sort=False):
    r = g.iloc[0].copy()
    costs = g.unit_cost.dropna()
    ref = cost_ref.get(code, np.nan)
    if len(costs) > 1 and costs.nunique() > 1 and not np.isnan(ref):
        r["unit_cost"] = costs.iloc[(costs - ref).abs().argmin()]; r["dup_cost_conflict"] = True
    elif len(costs) >= 1: r["unit_cost"] = costs.iloc[0]; r["dup_cost_conflict"] = False
    else: r["unit_cost"] = np.nan; r["dup_cost_conflict"] = False
    pr_ = g.unit_price.dropna(); r["unit_price"] = pr_.iloc[0] if len(pr_) else np.nan
    rows.append(r)
prod = pd.DataFrame(rows).reset_index(drop=True)
log("B8 Duplicates", "Duplicate product rows with different costs", prod.dup_cost_conflict.sum(), "Kept the cost closest to the median cost actually paid on receipts")
miss_cost = prod.unit_cost.isna()
prod.loc[miss_cost, "unit_cost"] = prod.loc[miss_cost, "product_code"].map(cost_ref)
log("B9 Gaps", "Unit cost blank in the product list", miss_cost.sum(), "Filled with the median cost actually paid on receipts")
prod["markup"] = prod.unit_price / prod.unit_cost
miss_price = prod.unit_price.isna()
prod.loc[miss_price, "unit_price"] = (prod.unit_cost * prod.groupby("category").markup.transform("median"))[miss_price].round(-2)
log("B9 Gaps", "Selling price blank", miss_price.sum(), "Cost x the median mark-up of its category, rounded to 100")
gap = ((prod.unit_cost / prod.product_code.map(cost_ref)) - 1).abs().max()
assert gap < 0.10, gap                                           # list cost and cost paid agree within 10% for every product
assert prod.supplier_id.notna().all() and prod.unit_price.gt(prod.unit_cost).all()
prod = prod[["product_code", "product_name", "category", "supplier_id", "pack_size", "unit_cost", "unit_price", "shelf_life_days"]].copy()
prod["product_name"] = prod.product_code.map(dict(zip(m.drop_duplicates("product_code").product_code, m.drop_duplicates("product_code").product_name)))
# names in the duplicate rows were capitals; use the first (normal) row
first_name = pd.read_excel(RAW / "product_master.xlsx", sheet_name="Products", header=3, dtype=object).dropna(subset=["Code"])
first_name = first_name[first_name.Code.astype(str).str.upper() != "TOTAL ITEMS"]
first_name["k"] = first_name.Code.astype(str).str.strip().str.upper()
prod["product_name"] = prod.product_code.map(first_name.drop_duplicates("k").set_index("k")["Product Name"]).str.strip()
prod["unit_cost"] = prod.unit_cost.round(0).astype(int); prod["unit_price"] = prod.unit_price.round(0).astype(int)
prod["shelf_life_days"] = prod.shelf_life_days.round(0).astype(int); prod["pack_size"] = prod.pack_size.astype(int)
prod["supplier_id"] = prod.supplier_id.astype(int)
assert len(prod) == 300 and prod.product_code.is_unique

# ================================================================== E. CHECKS AND SAVE
mv["order"] = mv.movement_type.map({"Opening": 0, "Receipt": 1, "Sale": 2, "Adjustment": 3})
mv = mv.sort_values(["movement_date", "order", "movement_id"]).reset_index(drop=True)
daily = mv.groupby(["product_code", "movement_date"]).qty_units.sum().reset_index()
daily["stock"] = daily.groupby("product_code").qty_units.cumsum()
assert daily.stock.min() >= 0, "stock went negative"
assert (mv[mv.movement_type == "Opening"].groupby("product_code").size() == 1).all()
log("E Checks", "Products whose running stock ever went below zero", int((daily.stock < 0).sum()), "None: every product has one opening balance and the ledger never goes negative")
log("E Checks", "Clean movement rows", len(mv), "")
out = mv[["movement_id", "movement_date", "product_code", "movement_type", "qty_units", "unit_cost", "ref", "reason"]].rename(columns={"ref": "reference"})
out.to_csv(CLEAN / "stock_movements_clean.csv", index=False, date_format="%Y-%m-%d")
prod.to_csv(CLEAN / "products_clean.csv", index=False)
pd.DataFrame(LOG).to_csv(DOCS / "cleaning_log.csv", index=False)
print(pd.DataFrame(LOG)[["step", "issue", "rows_affected"]].to_string(index=False))
print("unmatched rows:", len(unm), "units:", pd.to_numeric(unm.qty).abs().sum())
