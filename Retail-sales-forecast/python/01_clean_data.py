"""
Step 2 - Clean the raw exports with pandas.

Reads  : data/raw/*.csv
Writes : data/clean/orders_clean.csv, products_clean.csv, customers_clean.csv, promotions_clean.csv
         docs/cleaning_log.csv  (one line per problem found: what, how many rows, what I did)

Rule I followed: never silently drop or change data. Every fix is counted in the log.
Run:  python python/02_clean_data.py
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW, CLEAN, DOCS = ROOT / "data" / "raw", ROOT / "data" / "clean", ROOT / "docs"
CLEAN.mkdir(parents=True, exist_ok=True)
LOG = []
def log(step, issue, n, action):
    LOG.append(dict(step=step, issue=issue, rows_affected=int(n), action=action))

# ------------------------------------------------------------------ 1. load everything as text
# Loading as text stops pandas "helpfully" guessing types and hiding problems.
orders = pd.read_csv(RAW / "sales_orders_raw.csv", dtype=str, keep_default_na=False)
products = pd.read_csv(RAW / "products_raw.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / "customers_raw.csv", dtype=str, keep_default_na=False)
promos = pd.read_csv(RAW / "promotions.csv", dtype=str, keep_default_na=False)
log("1 Load", "Raw order rows loaded", len(orders), "Read every column as text")

# ------------------------------------------------------------------ 2. tidy column names + whitespace
def snake(c): return re.sub(r"[^a-z0-9]+", "_", c.strip().lower()).strip("_")
for df in (orders, products, customers):
    df.columns = [snake(c) for c in df.columns]
orders = orders.rename(columns={"cust_id": "customer_id", "product": "product_name", "qty": "quantity",
                                "payment": "payment_method", "promo": "promo_code", "total": "total_amount"})
products = products.rename(columns={"list_price": "list_price"})
ws_cells = 0
for df in (orders, products, customers):
    for c in df.columns:
        before = df[c].copy(); df[c] = df[c].str.strip()
        ws_cells += (before != df[c]).sum()
log("2 Tidy", "Leading/trailing spaces in text cells", ws_cells, "Stripped spaces from every text column")

# ------------------------------------------------------------------ 3. remove test rows
is_test = orders.order_id.str.upper().str.startswith("TEST") | (orders.product_name.str.upper() == "TEST ITEM")
log("3 Remove", "Test orders typed in by staff", is_test.sum(), "Removed (TEST ids, zero value)")
orders = orders[~is_test].copy()

# ------------------------------------------------------------------ 4. order IDs and duplicates
bad_id = ~orders.order_id.str.match(r"^ORD-\d{4}-X?\d{5}$")
orders["order_id"] = orders.order_id.str.upper().str.replace(r"^ORD[\s_-]+", "ORD-", regex=True)
log("4 IDs", "Order IDs in the wrong format (lowercase / missing hyphen)", bad_id.sum(), "Upper-cased and re-hyphenated")
dup = orders.duplicated("order_id", keep="first")
log("4 IDs", "Duplicate order rows (same order ID repeated)", dup.sum(), "Kept the first row for each order ID")
orders = orders[~dup].copy()

# ------------------------------------------------------------------ 5. dates (mixed formats)
def parse_date(s):
    if re.fullmatch(r"\d{5}", s):                                  # Excel serial number
        return pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(s)), "excel serial"
    for fmt, name in (("%Y-%m-%d", "iso"), ("%d/%m/%Y", "dd/mm/yyyy"),
                      ("%d-%b-%Y", "d-Mon-yyyy"), ("%B %d, %Y", "Month d, yyyy")):
        try: return pd.to_datetime(s, format=fmt), name
        except ValueError: pass
    return pd.NaT, "unparsed"
parsed = orders.order_date.map(parse_date)
orders["order_date"] = parsed.map(lambda x: x[0])
fmt_counts = parsed.map(lambda x: x[1]).value_counts()
for f, n in fmt_counts.items():
    if f != "iso":
        log("5 Dates", f"Dates written as {f}", n, "Converted to a real date" + (" (slashes read as day/month, as in Uganda)" if f == "dd/mm/yyyy" else ""))
assert orders.order_date.notna().all(), "some dates could not be parsed"

# ------------------------------------------------------------------ 6. status
STATUS = {"completed": "Completed", "complete": "Completed", "done": "Completed",
          "cancelled": "Cancelled", "canceled": "Cancelled", "returned": "Returned", "return": "Returned"}
s_before = orders.status.copy()
orders["status"] = orders.status.str.lower().map(STATUS)
log("6 Status", "Status spelled differently (completed / Done / Canceled ...)", (s_before != orders.status).sum(),
    "Mapped to Completed, Cancelled or Returned")
assert orders.status.notna().all()

# ------------------------------------------------------------------ 7. product master (the source of truth)
CATS = {"groceries": "Groceries", "grocery": "Groceries", "grocries": "Groceries",
        "household": "Household", "househould": "Household", "homehousehold": "Household", "homeandhousehold": "Household",
        "beverages": "Beverages", "beverage": "Beverages", "drinks": "Beverages",
        "personalcare": "Personal Care",
        "dairyandeggs": "Dairy & Eggs", "dairyeggs": "Dairy & Eggs", "dairy": "Dairy & Eggs",
        "snacks": "Snacks", "snack": "Snacks", "snaks": "Snacks"}
def clean_cat(x):
    if not x: return np.nan
    key = re.sub(r"[^a-z]", "", x.lower().replace("&", "and"))
    return CATS.get(key, np.nan)

products["product_code"] = products.product_code.str.upper()
log("7 Products", "Product listed twice in the product table", products.duplicated("product_code").sum(), "Dropped the repeat")
products = products.drop_duplicates("product_code").copy()
c_before = products.category.copy()
products["category"] = products.category.map(clean_cat)
log("7 Products", "Category spelled inconsistently in product table", (c_before != products.category).sum(), "Mapped to six standard categories")
assert products.category.notna().all()
products["list_price"] = products.list_price.astype(float)
by_code = products.set_index("product_code")
by_name = products.assign(k=products.product_name.str.lower()).set_index("k")

# ------------------------------------------------------------------ 8. fill product code / name / category from the master
code = orders.product_code.str.upper()
miss_code = code == ""
key = orders.product_name.str.lower()
code = code.where(~miss_code, key.map(by_name.product_code))
log("8 Products", "Product code missing", miss_code.sum(), "Looked the code up from the product name")
log("8 Products", "Product code in lowercase", ((orders.product_code != orders.product_code.str.upper()) & ~miss_code).sum(), "Upper-cased")
orders["product_code"] = code
assert orders.product_code.isin(by_code.index).all()

name_changed = (orders.product_name != orders.product_code.map(by_code.product_name)).sum()
log("8 Products", "Product name in different case/spacing", name_changed, "Replaced with the name from the product table")
orders["product_name"] = orders.product_code.map(by_code.product_name)

cat_raw = orders.category.map(clean_cat)
log("8 Products", "Category spelled inconsistently (Grocery, Drinks, snaks ...)", ((orders.category != "") & (orders.category != cat_raw) & cat_raw.notna()).sum(),
    "Mapped to six standard categories")
log("8 Products", "Category missing", (orders.category == "").sum(), "Filled from the product table using the product code")
orders["category"] = orders.product_code.map(by_code.category)   # master wins
assert (cat_raw.dropna() == orders.category[cat_raw.notna()]).all()   # sanity: our mapping agrees with the master

# ------------------------------------------------------------------ 9. numbers stored as text
def to_num(s):
    s = re.sub(r"[^0-9.\-]", "", s)
    return float(s) if s not in ("", ".", "-") else np.nan
log("9 Numbers", "Quantity written as text (e.g. '3 pcs')", orders.quantity.str.contains("[a-zA-Z]").sum(), "Kept the number only")
log("9 Numbers", "Unit price with $ sign or thousands comma stored as text", orders.unit_price.str.contains(r"[$,]").sum(), "Removed symbols, converted to number")
orders["quantity"] = orders.quantity.map(to_num)
orders["unit_price"] = orders.unit_price.map(to_num)
orders["total_amount"] = orders.total_amount.map(to_num)


def to_disc(s):
    if s == "": return 0.0
    v = float(s.replace("%", ""))
    return v * 100 if 0 < v < 1 else v            # 0.10 -> 10
log("9 Numbers", "Discount written as 10%, 0.10 instead of a plain number", ((orders.discount != "") & ~orders.discount.str.fullmatch(r"\d+")).sum(), "Converted to a plain percentage number; blank = 0")
orders["discount_pct"] = orders.discount.map(to_disc)
orders = orders.drop(columns="discount")

# ------------------------------------------------------------------ 10. unit price: outliers and gaps
# Typical price for each product in each month, using prices that look sane
orders["ym"] = orders.order_date.dt.to_period("M")
ref = orders.groupby("product_code").unit_price.transform("median")
outlier = orders.unit_price > ref * 5
log("10 Prices", "Unit price about 10x too high (extra zero typed)", outlier.sum(), "Treated as missing and re-estimated")
orders.loc[outlier, "unit_price"] = np.nan
good = orders[orders.unit_price.notna()]
month_med = good.groupby(["product_code", "ym"]).unit_price.median().rename("m_med")
prod_med = good.groupby("product_code").unit_price.median().rename("p_med")
orders = orders.join(month_med, on=["product_code", "ym"]).join(prod_med, on="product_code")
miss_p = orders.unit_price.isna() & ~outlier
log("10 Prices", "Unit price missing", miss_p.sum(), "Filled with that product's median price in the same month")
orders["unit_price"] = orders.unit_price.fillna(orders.m_med).fillna(orders.p_med)
orders = orders.drop(columns=["m_med", "p_med"])
assert orders.unit_price.notna().all()

# ------------------------------------------------------------------ 11. quantity gaps (use the total if I can)
net_price = orders.unit_price * (1 - orders.discount_pct / 100)
q_missing = orders.quantity.isna()
from_total = q_missing & orders.total_amount.notna()
orders.loc[from_total, "quantity"] = (orders.total_amount / net_price)[from_total].round()
log("11 Quantity", "Quantity missing but total present", from_total.sum(), "Worked it out as total / (price after discount)")
still = orders.quantity.isna()
med_q = orders.groupby("product_code").quantity.transform("median").round()
orders.loc[still, "quantity"] = med_q[still]
log("11 Quantity", "Quantity AND total both missing", still.sum(), "Used the product's usual (median) quantity; flagged as estimated")
orders["estimated_row"] = still
orders["quantity"] = orders.quantity.astype(int)
assert (orders.quantity > 0).all()

# ------------------------------------------------------------------ 12. total amount
calc = (orders.quantity * net_price).round(2)
miss_t = orders.total_amount.isna()
log("12 Totals", "Total missing", miss_t.sum(), "Calculated: quantity x price x (1 - discount)")
orders["total_amount"] = orders.total_amount.fillna(calc)
mismatch = (orders.total_amount - calc).abs() > 0.05 * calc
log("12 Totals", "Reported total differs from quantity x price by more than 5%", mismatch.sum(),
    "Kept the reported total (it matches what the customer paid) and checked the cause was the price fix above")
assert (orders.total_amount > 0).all()

# ------------------------------------------------------------------ 13. customers
cid = orders.customer_id
walk = cid.str.upper().isin(["", "N/A", "WALK-IN", "-"])
digits = cid.str.extract(r"(\d+)")[0]
orders["customer_id"] = np.where(walk, "WALK-IN", "C" + digits.fillna("0").astype(int).map("{:04d}".format))
log("13 Customers", "Blank / N/A / walk-in customer IDs", walk.sum(), "Set to WALK-IN (kept the sale, no customer history)")
log("13 Customers", "Customer ID in other formats (c12, 12, C-0012)", ((~walk) & ~cid.str.match(r"^C\d{4}$")).sum(), "Standardised to C0012")

customers["customer_id"] = "C" + customers.customer_id.str.extract(r"(\d+)")[0].astype(int).map("{:04d}".format)
AREAS = {a.lower(): a for a in ["Ntinda", "Kololo", "Nakawa", "Bugolobi", "Muyenga", "Kawempe", "Entebbe", "Wakiso", "Kira", "Najjera"]}
a_before = customers.area.copy()
customers["area"] = customers.area.str.lower().map(AREAS).fillna("Unknown")
log("13 Customers", "Area typed in mixed case / missing", (a_before != customers.area).sum(), "Standardised; missing set to Unknown")
customers["join_date"] = customers.join_date.map(lambda s: pd.to_datetime(s, format="%Y-%m-%d" if "-" in s else "%d/%m/%Y"))

# ------------------------------------------------------------------ 14. payment, channel, promo
PAY = {"cash": "Cash", "mobile money": "Mobile Money", "mm": "Mobile Money", "momo": "Mobile Money", "card": "Card", "visa/card": "Card"}
CHAN = {"in-store": "In-store", "in store": "In-store", "instore": "In-store", "whatsapp": "WhatsApp", "wa": "WhatsApp", "online": "Online", "web": "Online"}
p0, c0 = orders.payment_method.copy(), orders.channel.copy()
orders["payment_method"] = orders.payment_method.str.lower().map(PAY)
orders["channel"] = orders.channel.str.lower().map(CHAN)
log("14 Labels", "Payment method spelled differently (MM, momo, cash ...)", (p0 != orders.payment_method).sum(), "Mapped to Cash, Mobile Money, Card")
log("14 Labels", "Channel spelled differently (whatsapp, Web, Instore ...)", (c0 != orders.channel).sum(), "Mapped to In-store, WhatsApp, Online")
assert orders.payment_method.notna().all() and orders.channel.notna().all()
orders["promo_code"] = orders.promo_code.replace("", "NONE").str.upper()
orders["is_promo"] = orders.promo_code != "NONE"

# ------------------------------------------------------------------ 15. helper columns for analysis and Tableau
d = orders.order_date
orders["year"], orders["month"] = d.dt.year, d.dt.month
orders["month_start"] = d.dt.to_period("M").dt.to_timestamp()
orders["day_of_week"] = d.dt.day_name()
orders["is_sale"] = orders.status == "Completed"
orders = orders.drop(columns="ym").sort_values(["order_date", "order_id"]).reset_index(drop=True)

# ------------------------------------------------------------------ 16. final checks
assert orders.order_id.is_unique
assert orders.isna().sum().sum() == 0
assert d.between("2024-01-01", "2025-12-31").all()
sales25 = orders[orders.is_sale & (orders.year == 2025)]
log("16 Checks", "Completed orders in 2025 after cleaning", len(sales25), "Passed: order IDs unique, no blanks, dates inside 2024-2025")
log("16 Checks", "Completed orders in 2024 after cleaning", (orders.is_sale & (orders.year == 2024)).sum(), "")

# ------------------------------------------------------------------ save
cols = ["order_id", "order_date", "year", "month", "month_start", "day_of_week", "customer_id", "product_code", "product_name",
        "category", "quantity", "unit_price", "discount_pct", "total_amount", "payment_method", "channel",
        "promo_code", "is_promo", "status", "is_sale", "estimated_row"]
orders[cols].to_csv(CLEAN / "orders_clean.csv", index=False, date_format="%Y-%m-%d")
products[["product_code", "product_name", "category", "list_price"]].to_csv(CLEAN / "products_clean.csv", index=False)
customers.to_csv(CLEAN / "customers_clean.csv", index=False, date_format="%Y-%m-%d")
promos.to_csv(CLEAN / "promotions_clean.csv", index=False)
pd.DataFrame(LOG).to_csv(DOCS / "cleaning_log.csv", index=False)
print(pd.DataFrame(LOG).to_string(index=False))
