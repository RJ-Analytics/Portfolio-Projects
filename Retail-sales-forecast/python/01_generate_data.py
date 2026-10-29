"""
Step 1 - Generate a messy synthetic sales export (2024-2025) for a Kampala retail store.

Everything here is invented. The point is to create the same kinds of mess
you meet in a real POS export, so the cleaning step has real work to do.

Run:  python python/01_generate_data.py
Optional: python python/01_generate_data.py --truth path/to/truth.csv   (saves the true values, for testing the cleaning)
"""
import argparse, calendar, random
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
random.seed(SEED)
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- products
# (code, name, category, list price, typical max qty)
PRODUCTS = [
    # Groceries
    ("GRO001", "Maize Flour 2kg", "Groceries", 9, 12), ("GRO002", "Rice 5kg", "Groceries", 32, 6),
    ("GRO003", "Sugar 5kg", "Groceries", 26, 6), ("GRO004", "Cooking Oil 3L", "Groceries", 38, 6),
    ("GRO005", "Beans 2kg", "Groceries", 12, 10), ("GRO006", "Wheat Flour 2kg", "Groceries", 10, 10),
    ("GRO007", "Posho 10kg", "Groceries", 24, 8), ("GRO008", "Salt 1kg", "Groceries", 2, 20),
    ("GRO009", "Tomato Paste 400g", "Groceries", 4, 20), ("GRO010", "Spaghetti 500g", "Groceries", 3, 20),
    ("GRO011", "Tea Leaves 250g", "Groceries", 5, 15), ("GRO012", "Groundnuts 1kg", "Groceries", 11, 10),
    # Household
    ("HOU001", "Laundry Detergent 2kg", "Household", 21, 8), ("HOU002", "Dish Soap 750ml", "Household", 8, 12),
    ("HOU003", "Bleach 1L", "Household", 7, 12), ("HOU004", "Toilet Paper 10pk", "Household", 14, 10),
    ("HOU005", "Floor Cleaner 1L", "Household", 9, 10), ("HOU006", "Plastic Basin", "Household", 11, 5),
    ("HOU007", "Charcoal Stove", "Household", 42, 3), ("HOU008", "Mosquito Coil 10pk", "Household", 6, 15),
    ("HOU009", "Bed Sheets Set", "Household", 36, 4), ("HOU010", "Kettle 1.7L", "Household", 48, 2),
    ("HOU011", "Broom", "Household", 5, 8), ("HOU012", "Light Bulbs 4pk", "Household", 13, 8),
    # Beverages
    ("BEV001", "Bottled Water 12pk", "Beverages", 10, 12), ("BEV002", "Soda 500ml 12pk", "Beverages", 16, 10),
    ("BEV003", "Fruit Juice 1L", "Beverages", 5, 15), ("BEV004", "Instant Coffee 200g", "Beverages", 14, 8),
    ("BEV005", "Energy Drink 4pk", "Beverages", 9, 12), ("BEV006", "Malt Drink 6pk", "Beverages", 13, 10),
    ("BEV007", "Ginger Tea 20 bags", "Beverages", 4, 15), ("BEV008", "Drinking Chocolate 500g", "Beverages", 12, 8),
    # Personal Care
    ("PER001", "Bath Soap 3pk", "Personal Care", 6, 12), ("PER002", "Toothpaste 150ml", "Personal Care", 4, 15),
    ("PER003", "Body Lotion 400ml", "Personal Care", 11, 8), ("PER004", "Shampoo 400ml", "Personal Care", 10, 8),
    ("PER005", "Deodorant", "Personal Care", 7, 10), ("PER006", "Sanitary Pads 16pk", "Personal Care", 5, 15),
    ("PER007", "Razor Blades 5pk", "Personal Care", 4, 12), ("PER008", "Petroleum Jelly 250ml", "Personal Care", 5, 12),
    # Dairy & Eggs
    ("DAI001", "Fresh Milk 5L", "Dairy & Eggs", 12, 10), ("DAI002", "Yoghurt 500ml 6pk", "Dairy & Eggs", 9, 10),
    ("DAI003", "Eggs Tray (30)", "Dairy & Eggs", 11, 6), ("DAI004", "Butter 500g", "Dairy & Eggs", 8, 10),
    ("DAI005", "Cheese Block 400g", "Dairy & Eggs", 12, 8), ("DAI006", "Powdered Milk 900g", "Dairy & Eggs", 17, 8),
    ("DAI007", "Ghee 1L", "Dairy & Eggs", 15, 6), ("DAI008", "UHT Milk 1L 12pk", "Dairy & Eggs", 22, 6),
    # Snacks
    ("SNA001", "Biscuits 12pk", "Snacks", 8, 15), ("SNA002", "Crisps 10pk", "Snacks", 7, 15),
    ("SNA003", "Peanuts Pack 500g", "Snacks", 5, 15), ("SNA004", "Chocolate Bars 12pk", "Snacks", 14, 10),
    ("SNA005", "Popcorn 6pk", "Snacks", 5, 15), ("SNA006", "Sweets Jar", "Snacks", 6, 12),
    ("SNA007", "Cashew Nuts 250g", "Snacks", 9, 10), ("SNA008", "Cookies Tin", "Snacks", 12, 8),
]
CAT_WEIGHT = {"Groceries": 0.33, "Household": 0.20, "Beverages": 0.16,
              "Personal Care": 0.12, "Dairy & Eggs": 0.10, "Snacks": 0.09}
# Festive months push groceries, beverages and snacks a little harder
FESTIVE_TILT = {"Groceries": 1.15, "Beverages": 1.35, "Snacks": 1.4, "Household": 1.0,
                "Personal Care": 0.9, "Dairy & Eggs": 1.0}
products = pd.DataFrame(PRODUCTS, columns=["product_code", "product_name", "category", "list_price", "max_qty"])
products["list_price"] = (products["list_price"] * 3.5).round(2)   # scale so monthly sales land in the tens of thousands

# 2025 monthly order counts (sum = 8,400 valid orders) and 2024 (about 9% fewer, with its own seasonal shape)
M25 = [560, 545, 600, 610, 635, 625, 650, 680, 710, 760, 940, 1085]
assert sum(M25) == 8400
M24 = [520, 490, 545, 535, 540, 560, 575, 640, 610, 700, 790, 985]   # 2024 had its own, slightly different seasonal shape
PRICE_LEVEL = {2024: 0.95, 2025: 0.98}      # prices creep up over time
PRICE_LEVEL_H2_25 = 1.00

# ---------------------------------------------------------------- promotions
promos = pd.DataFrame([
    ("NEWYEAR", "New Year Staples", "2024-01-02", "2024-01-14", "Groceries", 10),
    ("SCHOOL", "Back to School", "2024-01-22", "2024-02-06", "Household", 12),
    ("EASTER", "Easter Offer", "2024-03-25", "2024-04-01", "All", 8),
    ("HEROES", "Heroes Day Weekend", "2024-06-07", "2024-06-10", "Beverages", 10),
    ("INDEP", "Independence Week", "2024-10-07", "2024-10-13", "Snacks", 12),
    ("BLACKFRI", "Black Friday", "2024-11-25", "2024-12-01", "All", 15),
    ("XMAS", "Christmas Sale", "2024-12-12", "2024-12-24", "All", 10),
    ("NEWYEAR", "New Year Staples", "2025-01-02", "2025-01-14", "Groceries", 10),
    ("SCHOOL", "Back to School", "2025-01-20", "2025-02-05", "Household", 12),
    ("EASTER", "Easter Offer", "2025-04-14", "2025-04-21", "All", 8),
    ("HEROES", "Heroes Day Weekend", "2025-06-06", "2025-06-09", "Beverages", 10),
    ("INDEP", "Independence Week", "2025-10-06", "2025-10-12", "Snacks", 12),
    ("BLACKFRI", "Black Friday", "2025-11-24", "2025-11-30", "All", 15),
    ("XMAS", "Christmas Sale", "2025-12-10", "2025-12-24", "All", 10),
], columns=["promo_code", "promo_name", "start_date", "end_date", "category", "discount_pct"])
promos["start_date"] = pd.to_datetime(promos["start_date"]); promos["end_date"] = pd.to_datetime(promos["end_date"])

def active_promos(d):
    m = promos[(promos.start_date <= d) & (promos.end_date >= d)]
    return m.to_dict("records")

# ---------------------------------------------------------------- customers
AREAS = ["Ntinda", "Kololo", "Nakawa", "Bugolobi", "Muyenga", "Kawempe", "Entebbe", "Wakiso", "Kira", "Najjera"]
N_CUST = 1800
cust = pd.DataFrame({
    "customer_id": [f"C{i:04d}" for i in range(1, N_CUST + 1)],
    "join_date": [date(2023, 1, 1) + timedelta(days=int(x)) for x in rng.integers(0, 900, N_CUST)],
    "area": rng.choice(AREAS, N_CUST, p=[.16, .08, .12, .11, .1, .1, .08, .09, .09, .07]),
})
# a few loyal heavy buyers: weight customers unevenly
cust_w = rng.pareto(2.2, N_CUST) + 1; cust_w /= cust_w.sum()

# ---------------------------------------------------------------- orders (truth)
DOW_W = np.array([0.85, 0.85, 0.9, 0.95, 1.2, 1.45, 0.9])      # Mon..Sun, Saturday busiest

def build_year(year, counts):
    rows = []
    for m in range(1, 13):
        ndays = calendar.monthrange(year, m)[1]
        days = [date(year, m, d) for d in range(1, ndays + 1)]
        w = np.array([DOW_W[d.weekday()] * (1.12 if d.day >= 25 else 1.0) *
                      (1.28 if active_promos(pd.Timestamp(d)) else 1.0) for d in days])
        w /= w.sum()
        festive = m in (11, 12)
        cw = {c: CAT_WEIGHT[c] * (FESTIVE_TILT[c] if festive else 1.0) for c in CAT_WEIGHT}
        for _ in range(counts[m - 1]):
            d = days[rng.choice(len(days), p=w)]
            cat = rng.choice(list(cw), p=np.array(list(cw.values())) / sum(cw.values()))
            p = products[products.category == cat].sample(1, random_state=int(rng.integers(1e9))).iloc[0]
            qmax = int(p.max_qty * (1.25 if festive else 1.0))
            qty = int(min(qmax, max(1, rng.geometric(0.28))))
            lvl = PRICE_LEVEL[year] if not (year == 2025 and m >= 7) else PRICE_LEVEL_H2_25
            price = round(p.list_price * lvl * rng.uniform(0.98, 1.02), 2)
            disc = 0
            for pr in active_promos(pd.Timestamp(d)):
                if pr["category"] in ("All", cat) and rng.random() < 0.85:
                    disc = max(disc, int(pr["discount_pct"])); code = pr["promo_code"]
            code = code if disc else ""
            total = round(qty * price * (1 - disc / 100), 2)
            rows.append(dict(order_date=d, product_code=p.product_code, product_name=p.product_name,
                             category=cat, qty=qty, unit_price=price, discount_pct=disc,
                             total=total, promo_code=code))
    return pd.DataFrame(rows)

t25, t24 = build_year(2025, M25), build_year(2024, M24)
truth = pd.concat([t24, t25], ignore_index=True)
truth = truth.sort_values("order_date", kind="stable").reset_index(drop=True)
truth["order_id"] = [f"ORD-{d.year}-{i:05d}" for i, d in enumerate(truth.order_date, 1)]
# restart numbering per year
truth["order_id"] = truth.groupby(truth.order_date.map(lambda x: x.year)).cumcount().add(1).map("{:05d}".format)
truth["order_id"] = "ORD-" + truth.order_date.map(lambda x: str(x.year)) + "-" + truth["order_id"]
truth["customer_id"] = np.where(rng.random(len(truth)) < 0.12, "", rng.choice(cust.customer_id, len(truth), p=cust_w))
truth["payment_method"] = rng.choice(["Cash", "Mobile Money", "Card"], len(truth), p=[.38, .5, .12])
truth["channel"] = rng.choice(["In-store", "WhatsApp", "Online"], len(truth), p=[.74, .16, .10])
truth["status"] = "Completed"

# extra non-completed orders (cancelled / returned) - generated like normal orders
extra_n = int(len(truth) * 0.06)
extra = truth.sample(extra_n, random_state=7).copy()
extra["status"] = rng.choice(["Cancelled", "Returned"], extra_n, p=[.65, .35])
extra["order_id"] = ["ORD-%s-X%05d" % (d.year, i) for i, d in enumerate(extra.order_date, 1)]
extra["order_date"] = extra.order_date.map(lambda d: d + timedelta(days=int(rng.integers(0, 3))))
extra["order_date"] = extra.order_date.map(lambda d: min(d, date(2025, 12, 31)))

full = pd.concat([truth, extra], ignore_index=True)

# ---------------------------------------------------------------- make it messy
MESS = {}                          # counts for the log (what the generator broke)
def count(k, n): MESS[k] = MESS.get(k, 0) + int(n)

def fmt_date(d, how):
    if how == "iso":   return d.strftime("%Y-%m-%d")
    if how == "dmy":   return d.strftime("%d/%m/%Y")
    if how == "mon":   return f"{d.day}-{d.strftime('%b')}-{d.year}"
    if how == "long":  return f"{d.strftime('%B')} {d.day}, {d.year}"
    if how == "serial": return str((d - date(1899, 12, 30)).days)

n = len(full)
how = rng.choice(["iso", "dmy", "mon", "long", "serial"], n, p=[.50, .24, .15, .08, .03])
for h in ["dmy", "mon", "long", "serial"]: count(f"date_format_{h}", (how == h).sum())
full["Order Date"] = [fmt_date(d, h) for d, h in zip(full.order_date, how)]

def variant(series, variants, p_messy):
    out = series.copy().astype(object)
    mask = rng.random(len(series)) < p_messy
    for i in np.where(mask)[0]:
        opts = variants.get(series.iloc[i])
        if opts: out.iloc[i] = random.choice(opts)
    return out

CAT_VAR = {"Groceries": ["groceries", "GROCERIES", "Grocery", "Grocries", "Groceries "],
           "Household": ["household", "Home & Household", "HOUSEHOLD", "House hold", " Household"],
           "Beverages": ["beverages", "Drinks", "BEVERAGES", "Beverage", "Beverages "],
           "Personal Care": ["personal care", "Personal-Care", "PersonalCare", "Personal care", "PERSONAL CARE"],
           "Dairy & Eggs": ["Dairy and Eggs", "dairy & eggs", "Dairy&Eggs", "Dairy", "DAIRY & EGGS"],
           "Snacks": ["snacks", "Snack", "SNACKS", "Snacks ", "Snaks"]}
cat_before = full.category.copy()
full["Category"] = variant(full.category, CAT_VAR, 0.16)
count("category_variants", (full["Category"] != cat_before).sum())
miss = rng.random(n) < 0.03; full.loc[miss, "Category"] = np.nan; count("category_missing", miss.sum())

pname_before = full.product_name.copy()
full["Product"] = full.product_name
mask = rng.random(n) < 0.12
full.loc[mask, "Product"] = [random.choice([s.lower(), s.upper(), s + " ", " " + s]) for s in full.loc[mask, "product_name"]]
count("product_name_case_space", mask.sum())

full["Product Code"] = full.product_code
mask = rng.random(n) < 0.05; full.loc[mask, "Product Code"] = full.loc[mask, "product_code"].str.lower(); count("product_code_lowercase", mask.sum())
mask = rng.random(n) < 0.025; full.loc[mask, "Product Code"] = np.nan; count("product_code_missing", mask.sum())

# order id: lowercase / trailing space variants
full["Order ID"] = full.order_id
mask = rng.random(n) < 0.04
full.loc[mask, "Order ID"] = [random.choice([s.lower(), s + " ", s.replace("ORD-", "ORD ")]) for s in full.loc[mask, "order_id"]]
count("order_id_format", mask.sum())

# customer id
cid = full.customer_id.copy().astype(object)
for i in range(n):
    c = cid.iloc[i]
    if c == "": 
        cid.iloc[i] = random.choice(["", "", "", "N/A", "walk-in", "-"]); continue
    r = rng.random()
    if r < .06: cid.iloc[i] = c.lower()
    elif r < .10: cid.iloc[i] = str(int(c[1:]))
    elif r < .13: cid.iloc[i] = f"C-{c[1:]}"
full["Cust ID"] = cid
count("customer_id_format_or_blank", (cid != full.customer_id).sum())

# quantity
q = full.qty.astype(object)
mask = rng.random(n) < 0.012
q[mask] = [f"{v} pcs" for v in full.qty[mask]]; count("qty_text", mask.sum())
mask = rng.random(n) < 0.02; q[mask] = np.nan; count("qty_missing", mask.sum())
full["Qty"] = q

# unit price
up = full.unit_price.astype(object)
mask = rng.random(n) < 0.03; up[mask] = np.nan; count("price_missing", mask.sum()); price_missing = mask
mask2 = (rng.random(n) < 0.006) & ~price_missing; up[mask2] = (full.unit_price[mask2] * 10).round(2); count("price_outlier_x10", mask2.sum())
mask3 = (rng.random(n) < 0.04) & ~price_missing & ~mask2
up[mask3] = [f"{v:,.2f}" if v >= 1000 else f"${v}" for v in full.unit_price[mask3]]; count("price_text_symbol", mask3.sum())
full["Unit Price"] = up

# discount
full["Discount"] = [("" if d == 0 and rng.random() < .5 else random.choice([f"{d}%", str(d), f"{d/100:.2f}"]) if d else
                    random.choice(["", "0", "0%"])) for d in full.discount_pct]

# total
tot = full.total.astype(object)
mask = rng.random(n) < 0.02; tot[mask] = np.nan; count("total_missing", mask.sum())
mask = (rng.random(n) < 0.05) & ~(tot.isna()); tot[mask] = [f"{v:,.2f}" for v in full.total[mask]]
full["Total"] = tot
both = full["Qty"].isna() & full["Total"].isna()
count("qty_and_total_both_missing", both.sum())

full["Payment"] = variant(full.payment_method,
    {"Cash": ["cash", "CASH ", "Cash "], "Mobile Money": ["MM", "momo", "Mobile money", "MOMO", "mobile money"], "Card": ["card", "CARD", "Visa/Card"]}, 0.2)
full["Channel"] = variant(full.channel,
    {"In-store": ["in store", "Instore", "IN-STORE", "In-Store"], "WhatsApp": ["whatsapp", "Whatsapp", "WA"], "Online": ["online", "Web", "ONLINE"]}, 0.15)
full["Promo"] = full.promo_code.replace("", np.nan)
full["Status"] = variant(full.status,
    {"Completed": ["completed", "COMPLETED", "Complete", "Done"], "Cancelled": ["cancelled", "Canceled", "CANCELLED"], "Returned": ["returned", "RETURNED", "Return"]}, 0.12)

cols = ["Order ID", "Order Date", "Cust ID", "Product Code", "Product", "Category", "Qty",
        "Unit Price", "Discount", "Total", "Payment", "Channel", "Promo", "Status"]
raw = full[cols].copy()

# duplicates (exact repeats from a double-click / re-export) and test rows
dups = raw.sample(int(len(raw) * 0.035), random_state=3); count("duplicate_rows", len(dups))
tests = pd.DataFrame({"Order ID": [f"TEST-{i:03d}" for i in range(1, 15)],
                      "Order Date": ["2025-03-03"] * 7 + ["2024-08-12"] * 7, "Cust ID": "TEST",
                      "Product Code": "TEST", "Product": "TEST ITEM", "Category": "Groceries",
                      "Qty": 1, "Unit Price": 0, "Discount": "", "Total": 0, "Payment": "Cash",
                      "Channel": "In-store", "Promo": np.nan, "Status": "Completed"})
count("test_rows", len(tests))
raw = pd.concat([raw, dups, tests], ignore_index=True).sample(frac=1, random_state=11).reset_index(drop=True)
raw.to_csv(RAW / "sales_orders_raw.csv", index=False)

# ---------------------------------------------------------------- products / customers raw
p_raw = products[["product_code", "product_name", "category", "list_price"]].copy()
p_raw["category"] = variant(p_raw.category, CAT_VAR, 0.25)
p_raw.loc[p_raw.sample(3, random_state=1).index, "product_name"] += " "
p_raw = pd.concat([p_raw, p_raw.iloc[[4]]], ignore_index=True)           # one repeated product
p_raw.columns = ["Product Code", "Product Name", "Category", "List Price"]
p_raw.to_csv(RAW / "products_raw.csv", index=False)

AREA_VAR = {a: [a.lower(), a.upper(), a + " "] for a in AREAS}
c_raw = cust.copy(); c_raw["area"] = variant(c_raw.area, AREA_VAR, 0.15)
c_raw["join_date"] = [d.strftime(random.choice(["%Y-%m-%d", "%d/%m/%Y"])) for d in c_raw.join_date]
c_raw.columns = ["Customer ID", "Join Date", "Area"]
c_raw.loc[c_raw.sample(40, random_state=5).index, "Area"] = np.nan
c_raw.to_csv(RAW / "customers_raw.csv", index=False)

promos_out = promos.copy(); promos_out["start_date"] = promos_out.start_date.dt.date; promos_out["end_date"] = promos_out.end_date.dt.date
promos_out.to_csv(RAW / "promotions.csv", index=False)

pd.Series(MESS).rename("rows_affected").to_csv(ROOT / "docs" / "generator_mess_counts.csv", header=True)

ap = argparse.ArgumentParser(); ap.add_argument("--truth"); a = ap.parse_args()
if a.truth:
    truth.assign(order_date=truth.order_date.astype(str)).to_csv(a.truth, index=False)

print(f"raw rows: {len(raw):,}  (valid 2025 orders = {len(t25):,}, valid 2024 orders = {len(t24):,})")
print(pd.Series(MESS).to_string())
