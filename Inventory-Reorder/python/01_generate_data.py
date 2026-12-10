"""
Step 1 - Generate the messy stock records for an invented grocery shop ("Green Valley Grocers", Kampala).

Creates, in data/raw:
  product_master.xlsx       the stock list the shop keeps in Excel (two sheets: Products, Old Codes)
  suppliers.csv             12 suppliers
  stock_movements_raw.csv   every stock movement in 2025: opening balance, receipts, sales, adjustments

Everything is invented. I built the stock history BACKWARDS from the stock level I wanted on 31 Dec 2025,
so that I know the true answers (which products are low, how much dairy cover there is) and can check
my cleaning against them. The shop's real problem is the one in my brief: some products are about to run out,
while others sit on shelves for two months.

Run:  python python/01_generate_data.py
Optional: --truth path.csv  saves the true end stock and daily sales per product (for testing the cleaning)
"""
import argparse, math, random
from pathlib import Path
import numpy as np
import pandas as pd
from openpyxl import Workbook

SEED = 2025
ROOT = Path(__file__).resolve().parent.parent
RAW, DOCS = ROOT / "data" / "raw", ROOT / "docs"
RAW.mkdir(parents=True, exist_ok=True)
DAYS = pd.date_range("2025-01-01", "2025-12-31")           # 365 days
N_DAYS = len(DAYS)
WD = np.array([d.weekday() for d in DAYS])                 # Mon=0
MON = np.array([d.month for d in DAYS])
MESS = {}
def count(k, n): MESS[k] = MESS.get(k, 0) + int(n)

# ------------------------------------------------------------------ suppliers
SUPPLIERS = [
    (1, "Fresh Dairies Ltd", "Kampala", 2, 7, "Mon,Tue,Wed,Thu,Fri,Sat"),
    (2, "Pearl Beverages Ltd", "Kampala", 3, 14, "Tue,Fri"),
    (3, "Nile Grain Millers", "Jinja", 5, 30, "Mon,Thu"),
    (4, "Savannah Oils & Spices", "Kampala", 4, 21, "Wed,Sat"),
    (5, "Lakeview Wholesale", "Entebbe", 6, 30, "Tue,Thu"),
    (6, "Crunch Foods Uganda", "Mbale", 5, 21, "Mon,Fri"),
    (7, "Sunrise Foods Ltd", "Kampala", 4, 14, "Mon,Thu"),
    (8, "CleanHome Distributors", "Kampala", 7, 30, "Wed"),
    (9, "Glow Personal Care Ltd", "Kampala", 8, 30, "Thu"),
    (10, "MamaCare Health Supplies", "Wakiso", 7, 30, "Tue"),
    (11, "Kampala Cash & Carry", "Kampala", 1, 0, "Mon,Tue,Wed,Thu,Fri,Sat"),
    (12, "Eastern Imports Ltd", "Mombasa (import)", 10, 45, "Fri"),
]
sup = pd.DataFrame(SUPPLIERS, columns=["supplier_id", "supplier_name", "city", "lead_time_days", "payment_terms_days", "delivery_days"])
DAYMAP = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5}
sup_days = {r.supplier_id: [DAYMAP[x] for x in r.delivery_days.split(",")] for r in sup.itertuples()}

# ------------------------------------------------------------------ product catalogue
# category -> (code prefix, brands, items[(name, [(size, price UGX)])])
CAT = {
 "Dairy & Eggs": ("DAI", ["Kisoro", "Lakeside", "Daisy"], [
    ("Long-Life Milk", [("500ml", 1400), ("1L", 2600), ("5L", 12000)]), ("UHT Milk", [("500ml", 1800), ("1L", 3400)]),
    ("Plain Yoghurt", [("250ml", 1500), ("500ml", 2800), ("1L", 5000)]), ("Strawberry Yoghurt", [("250ml", 1700), ("500ml", 3000)]),
    ("Vanilla Yoghurt", [("250ml", 1700), ("500ml", 3000)]), ("Butter", [("250g", 6500), ("500g", 12000)]),
    ("Ghee", [("500ml", 11000), ("1L", 20000)]), ("Cheese Slices", [("200g", 8500)]), ("Cheddar Block", [("250g", 14000), ("500g", 26000)]),
    ("Cooking Cream", [("250ml", 5500)]), ("Eggs Tray", [("30 pcs", 12000)]), ("Eggs Half Tray", [("15 pcs", 6500)]),
    ("Powdered Milk", [("400g", 14000), ("900g", 30000)])]),
 "Drinks": ("DRI", ["Pearl", "Savanna", "Zest"], [
    ("Bottled Water", [("500ml", 1000), ("1.5L", 2000), ("5L", 4500)]), ("Cola Soda", [("300ml", 1200), ("500ml", 1800), ("2L", 3800)]),
    ("Orange Soda", [("300ml", 1200), ("500ml", 1800), ("2L", 3800)]), ("Lemon Soda", [("300ml", 1200), ("500ml", 1800), ("2L", 3800)]),
    ("Mango Juice", [("500ml", 3500), ("1L", 6000)]), ("Passion Juice", [("500ml", 3500), ("1L", 6000)]),
    ("Energy Drink", [("250ml", 2500), ("500ml", 4000)]), ("Malt Drink", [("330ml", 2800)]), ("Ginger Beer", [("500ml", 2000)]),
    ("Sports Drink", [("500ml", 3000)]), ("Iced Tea", [("500ml", 2500)])]),
 "Grains & Cereals": ("GRA", ["Nile", "Golden Mill", "Harvest"], [
    ("Maize Flour", [("1kg", 3000), ("2kg", 5800), ("5kg", 14000)]), ("Posho", [("10kg", 26000)]),
    ("Rice", [("1kg", 4500), ("2kg", 8800), ("5kg", 21000)]), ("Wheat Flour", [("1kg", 3600), ("2kg", 7000)]),
    ("Millet Flour", [("1kg", 5000)]), ("Sorghum Flour", [("1kg", 4800)]), ("Oats", [("500g", 6000)]), ("Cornflakes", [("500g", 9000)]),
    ("Spaghetti", [("500g", 3200)]), ("Macaroni", [("500g", 3200)]), ("Beans", [("1kg", 5500), ("2kg", 10500)]),
    ("Cassava Flour", [("1kg", 4000)]), ("Porridge Mix", [("500g", 5500)])]),
 "Cooking Essentials": ("COO", ["Savannah", "Sunpure", "Mama's"], [
    ("Cooking Oil", [("1L", 6500), ("3L", 18000), ("5L", 29000)]), ("Sugar", [("1kg", 4500), ("2kg", 8800), ("5kg", 21000)]),
    ("Salt", [("500g", 1200), ("1kg", 2000)]), ("Tomato Paste", [("70g", 1000), ("400g", 4000)]), ("Beef Stock Cubes", [("20pk", 3000)]),
    ("Curry Powder", [("100g", 2500)]), ("Pilau Masala", [("100g", 2800)]), ("Black Pepper", [("50g", 3500)]),
    ("Baking Powder", [("100g", 2200)]), ("Vinegar", [("500ml", 2500)]), ("Margarine", [("500g", 7500)]),
    ("Tea Leaves", [("250g", 5500)]), ("Coffee Powder", [("200g", 9000)]), ("Honey", [("500g", 14000)])]),
 "Canned & Packaged": ("CAN", ["Eastern", "Lakeview", "Choice"], [
    ("Baked Beans", [("400g", 4200)]), ("Sweetcorn", [("400g", 4500)]), ("Tuna", [("185g", 6500)]), ("Sardines", [("125g", 3800)]),
    ("Green Peas", [("400g", 4200)]), ("Chopped Tomatoes", [("400g", 4000)]), ("Peanut Butter", [("400g", 7500), ("800g", 14000)]),
    ("Jam", [("450g", 6500)]), ("Instant Noodles", [("70g", 900), ("5pk", 4300)]), ("Soup Mix", [("60g", 1500)]),
    ("Coconut Milk", [("400ml", 4800)]), ("Evaporated Milk", [("410g", 4500)]), ("Custard Powder", [("250g", 4000)]),
    ("Pickles", [("400g", 5500)]), ("Tomato Sauce", [("500ml", 5000)]), ("Mayonnaise", [("400ml", 6500)])]),
 "Snacks & Biscuits": ("SNA", ["Crunch", "Tasty", "Mbale"], [
    ("Cream Biscuits", [("200g", 3000)]), ("Digestive Biscuits", [("400g", 5000)]), ("Glucose Biscuits", [("100g", 1000)]),
    ("Potato Crisps", [("50g", 1500), ("150g", 3500)]), ("Cheese Puffs", [("60g", 1200)]), ("Chocolate Bar", [("40g", 2500)]),
    ("Chocolate Block", [("100g", 6500)]), ("Sweets Jar", [("500g", 8000)]), ("Salted Peanuts", [("200g", 3000)]),
    ("Cashew Nuts", [("200g", 10000)]), ("Popcorn", [("100g", 2000)]), ("Cookies", [("150g", 3800)]), ("Wafers", [("90g", 2200)]),
    ("Chewing Gum", [("12pk", 2500)])]),
 "Breakfast Foods": ("BKF", ["Sunrise", "Golden", "Daily"], [
    ("Cereal Bars", [("6pk", 7500)]), ("Muesli", [("500g", 11000)]), ("Pancake Mix", [("500g", 5500)]), ("Instant Oats Sachets", [("10pk", 6000)]),
    ("Chocolate Spread", [("400g", 9500)]), ("Breakfast Biscuits", [("300g", 4500)]), ("Rusks", [("250g", 4000)]), ("Granola", [("400g", 12000)]),
    ("Hot Chocolate Sachets", [("10pk", 7000)]), ("Tea Bags", [("100pk", 6500)]), ("Coffee Sachets", [("20pk", 6000)]), ("Honey Squeeze", [("350g", 9000)])]),
 "Household": ("HOU", ["CleanHome", "Sparkle", "Brite"], [
    ("Laundry Detergent", [("500g", 3500), ("1kg", 6500), ("2kg", 12000)]), ("Bar Soap", [("800g", 4000)]),
    ("Dish Soap", [("500ml", 3000), ("1L", 5500)]), ("Bleach", [("750ml", 3000), ("2L", 6500)]), ("Floor Cleaner", [("1L", 5500)]),
    ("Toilet Paper", [("10pk", 9000)]), ("Paper Towels", [("2pk", 7000)]), ("Trash Bags", [("20pk", 5500)]), ("Sponges", [("3pk", 2500)]),
    ("Matches", [("10pk", 1500)]), ("Candles", [("6pk", 4500)]), ("Insecticide Spray", [("300ml", 9500)]),
    ("Air Freshener", [("300ml", 8000)]), ("Light Bulb", [("12W", 6000)])]),
 "Personal Care": ("PER", ["Glow", "Pure", "Velvet"], [
    ("Bath Soap", [("100g", 1800), ("3pk", 5000)]), ("Toothpaste", [("75ml", 3500), ("150ml", 6000)]), ("Toothbrush", [("single", 2500)]),
    ("Body Lotion", [("200ml", 7000), ("400ml", 12500)]), ("Shampoo", [("250ml", 6500), ("400ml", 10000)]),
    ("Conditioner", [("250ml", 7000)]), ("Roll-on Deodorant", [("50ml", 4500)]), ("Body Spray", [("150ml", 8500)]),
    ("Petroleum Jelly", [("100ml", 3500), ("250ml", 6500)]), ("Sanitary Pads", [("8pk", 3500), ("16pk", 6500)]),
    ("Razor", [("3pk", 4500)]), ("Hand Wash", [("250ml", 4000)]), ("Talc Powder", [("200g", 5000)])]),
 "Baby & Health": ("BAB", ["MamaCare", "TinyTots", "Wellness"], [
    ("Diapers Newborn", [("20pk", 22000)]), ("Diapers Small", [("30pk", 32000)]), ("Diapers Medium", [("28pk", 33000)]),
    ("Diapers Large", [("26pk", 34000)]), ("Baby Wipes", [("80pk", 7000)]), ("Baby Lotion", [("200ml", 9000)]),
    ("Baby Powder", [("200g", 6500)]), ("Infant Formula", [("400g", 32000), ("900g", 62000)]), ("Baby Cereal", [("350g", 12000)]),
    ("Baby Soap", [("100g", 3000)]), ("Paracetamol", [("16 tabs", 2000)]), ("Plasters", [("20pk", 3000)]),
    ("Hand Sanitiser", [("250ml", 6000), ("500ml", 10000)]), ("Vitamin C", [("30 tabs", 9000)]), ("ORS Sachets", [("5pk", 4500)]),
    ("Face Masks", [("10pk", 5000)]), ("Cough Syrup", [("100ml", 7500)])]),
}
# n products, main supplier, alternative suppliers, daily demand (units), days between deliveries,
# shelf life (days), markup, carton sizes, cover range (days) for products that are NOT low, shrinkage, how many below the 14-day minimum
SPEC = {
 "Dairy & Eggs":       dict(n=30, sup=1,  alt=[11],     lam=12, cycle=4,  shelf=(30, 150),  mk=(.18, .28), packs=[1, 6, 12],     cov=(15.5, 28), shrink=.020, lows=17),
 "Drinks":             dict(n=36, sup=2,  alt=[11, 12], lam=10, cycle=10, shelf=(180, 365), mk=(.15, .25), packs=[6, 12, 24],   cov=(38, 80),   shrink=.003, lows=0),
 "Grains & Cereals":   dict(n=32, sup=3,  alt=[5, 11],  lam=7,  cycle=14, shelf=(180, 365), mk=(.12, .20), packs=[1, 5, 10, 12], cov=(38, 75),  shrink=.003, lows=0),
 "Cooking Essentials": dict(n=30, sup=4,  alt=[5, 11],  lam=7,  cycle=12, shelf=(365, 720), mk=(.12, .22), packs=[6, 12],       cov=(18, 45),   shrink=.002, lows=3),
 "Canned & Packaged":  dict(n=34, sup=5,  alt=[12, 11], lam=4,  cycle=14, shelf=(540, 900), mk=(.18, .30), packs=[6, 12, 24],   cov=(20, 50),   shrink=.002, lows=3),
 "Snacks & Biscuits":  dict(n=30, sup=6,  alt=[11],     lam=5,  cycle=10, shelf=(120, 300), mk=(.20, .32), packs=[6, 12, 24],   cov=(16, 42),   shrink=.004, lows=2),
 "Breakfast Foods":     dict(n=20, sup=7,  alt=[11],     lam=6,  cycle=10, shelf=(180, 540), mk=(.20, .30), packs=[6, 12, 24],   cov=(18, 40),   shrink=.004, lows=0),
 "Household":          dict(n=30, sup=8,  alt=[5, 11],  lam=3,  cycle=14, shelf=(720, 1500), mk=(.20, .35), packs=[1, 6, 12],   cov=(20, 70),   shrink=.003, lows=1),
 "Personal Care":      dict(n=28, sup=9,  alt=[11],     lam=3,  cycle=14, shelf=(540, 1080), mk=(.22, .38), packs=[1, 6, 12],   cov=(20, 70),   shrink=.003, lows=1),
 "Baby & Health":      dict(n=30, sup=10, alt=[11, 5],  lam=2,  cycle=14, shelf=(365, 900), mk=(.18, .30), packs=[1, 6, 12],   cov=(18, 55),   shrink=.003, lows=0),
}
assert sum(s["n"] for s in SPEC.values()) == 300 and sum(s["lows"] for s in SPEC.values()) == 27
SEASON = np.array([.95, .92, .97, .98, 1.0, 1.0, 1.02, 1.02, 1.03, 1.08, 1.15, 1.30])[MON - 1]   # December is the peak
DOW = np.array([.9, .9, .95, 1.0, 1.2, 1.3, .75])[WD]; DOW = DOW / DOW.mean()
LAST90 = slice(N_DAYS - 90, N_DAYS)                                                          # 3 Oct - 31 Dec

def build_catalogue(seed_extra):
    r = np.random.default_rng(SEED + seed_extra)
    rows = []
    for cat, (prefix, brands, items) in CAT.items():
        sp = SPEC[cat]
        combos = [(b, it, size, price) for b in brands for it, sizes in items for size, price in sizes]
        pick = r.permutation(len(combos))[: sp["n"]]
        pick = sorted(pick)                                 # keep the catalogue order tidy
        for k, ix in enumerate(pick, 1):
            b, it, size, price = combos[ix]
            price = int(round(price * r.uniform(0.92, 1.12) / 100) * 100)
            mk = r.uniform(*sp["mk"])
            rows.append(dict(product_code=f"{prefix}-{k:03d}", product_name=f"{b} {it} {size}", category=cat,
                             pack_size=int(r.choice(sp["packs"])), unit_price=price, unit_cost=int(round(price / (1 + mk) / 50) * 50),
                             supplier_id=int(sp["sup"] if r.random() < .82 else r.choice(sp["alt"])),
                             shelf_life_days=int(r.integers(sp["shelf"][0], sp["shelf"][1] + 1))))
    return pd.DataFrame(rows)

def attempt(seed_extra):
    r = np.random.default_rng(SEED + 100 + seed_extra)
    p = build_catalogue(seed_extra)
    cat_of = p.category.values
    # ---- who is low, who is dead (no sales since 1 Oct)
    low = np.zeros(len(p), bool)
    for cat, sp in SPEC.items():
        idx = np.where(cat_of == cat)[0]
        low[r.choice(idx, sp["lows"], replace=False)] = True
    dead_pool = np.where(np.isin(cat_of, ["Household", "Personal Care", "Baby & Health"]) & ~low)[0]
    dead = np.zeros(len(p), bool); dead[r.choice(dead_pool, 6, replace=False)] = True
    # ---- daily demand level of every product
    base = np.array([SPEC[c]["lam"] for c in cat_of]) * r.lognormal(0, 0.55, len(p))
    base = np.clip(base, 0.8, None)
    is_dairy = cat_of == "Dairy & Eggs"
    seas90 = (SEASON * DOW)[LAST90].mean()
    for m in np.arange(2.0, 9.0, 0.25):                     # make the low dairy lines the big sellers (milk, yoghurt)
        lam = base.copy(); lam[is_dairy & low] *= m; lam[is_dairy & ~low] *= 0.5
        w = lam * seas90
        cb = r.uniform(0.7, 1.3, len(p))
        c_non = np.array([r.uniform(*SPEC[c]["cov"]) for c in cat_of])
        d = is_dairy
        kappa = (9.0 * w[d].sum() - (c_non * w)[d & ~low].sum()) / (cb * w)[d & low].sum()
        if 5.0 <= kappa <= 8.5: break
    else:
        return None
    lam[dead] = base[dead] * 0.5
    # ---- simulate a year of sales
    mu = lam[:, None] * (SEASON * DOW)[None, :]
    mu[dead, 273:] = 0                                      # dead stock: nothing sold from 1 October
    sales = r.poisson(mu * r.gamma(8, 1 / 8, size=mu.shape))
    avg90 = sales[:, LAST90].mean(axis=1)
    # ---- the stock level I want on 31 Dec: cover in days x average daily sales
    cover = c_non.copy()
    cover[low & ~is_dairy] = r.uniform(2.5, 12.5, (low & ~is_dairy).sum())
    cover[low & is_dairy] = cb[low & is_dairy] * kappa
    w90 = avg90.copy()
    kappa = (9.0 * w90[d].sum() - (c_non * w90)[d & ~low].sum()) / (cb * w90)[d & low].sum()
    cover[low & is_dairy] = cb[low & is_dairy] * kappa
    if not ((cover[low & is_dairy] >= 2.5).all() and (cover[low & is_dairy] <= 12.8).all()): return None
    end = np.maximum(1, np.rint(cover * avg90)).astype(int)
    end[dead] = np.rint(lam[dead] * r.uniform(40, 120, dead.sum())).astype(int) + 5
    # nudge the biggest low dairy line so dairy cover is exactly 9.0 days after rounding
    target = int(round(9.0 * avg90[d].sum())); big = np.where(d & low)[0][np.argmax(avg90[d & low])]
    end[big] += target - end[d].sum()
    return p, low, dead, lam, sales, avg90, end

for k in range(40):
    out = attempt(k)
    if out: break
else:
    raise SystemExit("could not build a consistent catalogue")
prod, LOW, DEAD, LAM, SALES, AVG90, END = out
prod["avg90_true"] = AVG90; prod["end_stock_true"] = END
prod["is_low_true"] = LOW

# ------------------------------------------------------------------ build each product's stock ledger BACKWARDS from the end stock
rng = np.random.default_rng(SEED + 7)
LOSS_NOTES = {"Dairy & Eggs": ["Expired", "Expired", "Damaged"]}
rows = []        # (date idx, type, product row, qty (units), unit_cost, note)
min_stock = 10**9
for i, p in prod.iterrows():
    sp = SPEC[p.category]
    s = SALES[i]; lam = LAM[i]; E = int(END[i]); pack = int(p.pack_size)
    Q = max(pack, int(round(lam * sp["cycle"] * rng.uniform(.9, 1.1) / pack)) * pack)
    floor_ = max(1, int(round(lam * rng.uniform(1.5, 3))))
    H = int(max(E + rng.uniform(-.5, .5) * Q, floor_ + Q))
    deliv = sup_days[int(p.supplier_id)]
    # adjustments: write-offs and small count corrections
    ev = {}
    for t in range(N_DAYS):
        if rng.random() < sp["shrink"] * (1.0 if lam >= 1 else 0.5):
            ev.setdefault(t, []).append((-max(1, int(round(lam * rng.uniform(.3, 1.5)))), rng.choice(LOSS_NOTES.get(p.category, ["Damaged", "Damaged", "Missing"]))))
        if rng.random() < .004:
            ev.setdefault(t, []).append((int(rng.integers(1, 4)) * (-1 if rng.random() < .6 else 1), "Count correction"))
    stock = E; recs = []
    for t in range(N_DAYS - 1, -1, -1):
        r_ = Q if (stock >= H and WD[t] in deliv) else 0
        a = sum(q for q, _ in ev.get(t, []))
        prev = stock - r_ + s[t] - a
        if prev < 0: ev[t] = []; a = 0; prev = stock - r_ + s[t]
        if r_: recs.append((t, "RECEIPT", r_))
        stock = prev; min_stock = min(min_stock, stock)
    opening = stock
    cost0 = float(p.unit_cost)
    recs.append((0, "OPENING", opening))
    for t, typ, q in recs:
        if typ == "RECEIPT":
            rows.append((t, typ, i, q, int(round(cost0 * (1 + .03 * t / 365) * rng.uniform(.98, 1.02) / 10) * 10), ""))
        else:
            rows.append((t, typ, i, q, int(cost0), ""))
    for t in range(N_DAYS):
        if s[t] > 0: rows.append((t, "SALE", i, int(s[t]), 0, ""))
        for q, note in ev.get(t, []): rows.append((t, "ADJUSTMENT", i, q, 0, note))
assert min_stock >= 0

led = pd.DataFrame(rows, columns=["t", "type", "pi", "qty", "unit_cost", "note"])
led["order"] = led.type.map({"OPENING": 0, "RECEIPT": 1, "SALE": 2, "ADJUSTMENT": 3})
led = led.sort_values(["t", "order", "pi"], kind="stable").reset_index(drop=True)
led["mvt_id"] = [f"MV{i:06d}" for i in range(1, len(led) + 1)]
led["date"] = DAYS[led.t.values]

# ------------------------------------------------------------------ make it messy
codes = prod.product_code.values; names = prod.product_name.values; packs = prod.pack_size.values
OLD = {}                                         # 15 products were renumbered on 1 March 2025
for i in rng.choice(len(prod), 15, replace=False):
    OLD[i] = f"{prod.category[i][0]}-{int(rng.integers(1000, 9999))}"
n = len(led)
raw = pd.DataFrame({"Mvt ID": led.mvt_id})

# date
how = rng.choice(["iso", "dmy", "mon", "iso_time", "serial"], n, p=[.45, .30, .15, .08, .02])
def fd(d, h):
    if h == "iso": return d.strftime("%Y-%m-%d")
    if h == "dmy": return d.strftime("%d/%m/%Y")
    if h == "mon": return f"{d.day}-{d.strftime('%b')}-{d.strftime('%y')}"
    if h == "iso_time": return d.strftime("%Y-%m-%d") + f" {rng.integers(7, 20):02d}:{rng.integers(0, 60):02d}"
    return str((d - pd.Timestamp("1899-12-30")).days)
raw["Date"] = [fd(d, h) for d, h in zip(led.date, how)]
for h in ["dmy", "mon", "iso_time", "serial"]: count(f"date_format_{h}", (how == h).sum())
typo = rng.choice(np.where(how == "iso")[0], 12, replace=False)
raw.loc[typo, "Date"] = raw.loc[typo, "Date"].str.replace("2025", "2052"); count("date_year_typo", 12)

# product code and description
pc = []
for pi, d in zip(led.pi, led.date):
    c = codes[pi]
    if pi in OLD and d < pd.Timestamp("2025-03-01"): c = OLD[pi]; count("old_code_used", 1)
    else:
        r_ = rng.random()
        if r_ < .06: c = c.lower(); count("code_lowercase", 1)
        elif r_ < .11: c = c.replace("-", " "); count("code_space_not_hyphen", 1)
        elif r_ < .15: c = c.replace("-", ""); count("code_no_hyphen", 1)
        elif r_ < .153: c = c.replace("0", "O", 1); count("code_letter_O_for_zero", 1)
        elif r_ < .156: c = ""; count("code_blank", 1)
    pc.append(c)
raw["Prod Code"] = pc
desc = []
for pi in led.pi:
    s = names[pi]; r_ = rng.random()
    if r_ < .06: s = s.upper()
    elif r_ < .12: s = s.lower()
    elif r_ < .16: s = s + " "
    elif r_ < .19: s = s.replace("ml", " ml").replace("kg", " kg")
    desc.append(s)
raw["Description"] = desc

# type, quantity, unit of measure, unit cost
TYPE_VAR = {"SALE": ["SALE", "Sale", "sales", "POS Sale", "SOLD"], "RECEIPT": ["RECEIPT", "Received", "GRN", "Goods In", "receipt"],
            "ADJUSTMENT": ["ADJ", "Adjustment", "adjustment", "Stock adj"], "OPENING": ["OPENING", "Opening Bal", "B/F"]}
raw["Type"] = [rng.choice(TYPE_VAR[t]) for t in led.type]
qty, uom, cost = [], [], []
UNIT = ["pcs", "PCS", "unit", "Units", "each"]; CTN = ["ctn", "CTN", "Carton", "carton", "Cartons"]
for t, q, pi, uc, d in zip(led.type, led.qty, led.pi, led.unit_cost, led.date):
    if t == "SALE":
        neg = rng.random() < (.8 if d < pd.Timestamp("2025-07-01") else .1)       # the old till wrote sales as negatives
        qty.append(-q if neg else q); uom.append(rng.choice(UNIT)); cost.append("")
        count("sale_written_negative", neg)
    elif t == "RECEIPT" and packs[pi] > 1 and rng.random() < .35:
        qty.append(q // packs[pi]); uom.append(rng.choice(CTN)); cost.append(uc * packs[pi]); count("receipt_in_cartons", 1)
    else:
        qty.append(q); uom.append(rng.choice(UNIT)); cost.append(uc if t in ("RECEIPT", "OPENING") else "")
raw["Qty"] = qty; raw["UoM"] = uom; raw["Unit Cost"] = cost
miss = (raw.Type.isin(TYPE_VAR["RECEIPT"])) & (rng.random(n) < .03); raw.loc[miss, "Unit Cost"] = ""; count("receipt_cost_blank", miss.sum())
ref = []
for t, d, mid in zip(led.type, led.date, led.mvt_id):
    ref.append({"SALE": f"POS-Z-{d:%Y%m%d}", "RECEIPT": f"GRN-{mid[2:]}", "ADJUSTMENT": f"ADJ-{mid[2:]}", "OPENING": "B/F"}[t])
raw["Ref"] = ref
NOTE_VAR = {"Expired": ["expired", "EXPIRED", "Expiry", "expired - dumped"], "Damaged": ["Damaged", "damaged in transit", "Broken", "breakage"],
            "Missing": ["Missing", "missing", "not found"], "Count correction": ["Stock count", "count corr.", "Count correction"]}
raw["Notes"] = [rng.choice(NOTE_VAR[x]) if (x and rng.random() < .88) else "" for x in led.note]

# rows that belong to no product (till "misc" items) and duplicated exports
misc = pd.DataFrame({"Mvt ID": [f"MX{i:03d}" for i in range(1, 11)],
                     "Date": [fd(DAYS[int(t)], "iso") for t in rng.integers(10, 350, 10)], "Prod Code": [f"TEMP-{i:02d}" for i in range(1, 11)],
                     "Description": "Misc item", "Type": "SALE", "Qty": rng.integers(1, 4, 10), "UoM": "pcs", "Unit Cost": "", "Ref": "POS-MISC", "Notes": ""})
count("misc_rows_no_product", 10)
dup_ix = set(rng.choice(n, int(n * .015), replace=False)); count("duplicate_rows", len(dup_ix))
parts = []
for i in range(n):
    parts.append(raw.iloc[[i]])
    if i in dup_ix: parts.append(raw.iloc[[i]])
out = pd.concat(parts, ignore_index=True)
slots = rng.choice(len(out), 10, replace=False)                                  # drop the misc rows in at random places
for s_, (_, mr) in zip(sorted(slots, reverse=True), misc.iterrows()):
    out = pd.concat([out.iloc[:s_], mr.to_frame().T, out.iloc[s_:]], ignore_index=True)
out.to_csv(RAW / "stock_movements_raw.csv", index=False)

# ------------------------------------------------------------------ the shop's stock list (Excel) with its own mess
CATV = {"Dairy & Eggs": ["Dairy", "dairy & eggs", "Dairy and Eggs"], "Drinks": ["Drinks & Beverages", "drinks", "Beverages"],
        "Grains & Cereals": ["Grains", "grains & cereals", "Cereals"], "Cooking Essentials": ["Cooking essentials", "Cooking", "COOKING ESSENTIALS"],
        "Canned & Packaged": ["Canned", "canned & packaged", "Packaged Foods"], "Snacks & Biscuits": ["Snacks", "snacks & biscuits", "Biscuits"],
        "Breakfast Foods": ["Breakfast", "breakfast foods", "BREAKFAST FOODS"], "Household": ["House hold", "household", "HOUSEHOLD"],
        "Personal Care": ["Personal care", "personal-care", "PERSONAL CARE"], "Baby & Health": ["Baby and Health", "baby & health", "Baby/Health"]}
SUPV = {1: ["Fresh Dairies", "FRESH DAIRIES LTD.", "Fresh Dairies Limited", "Fresh Dairy Ltd"], 2: ["Pearl Beverages", "Pearl Bev. Ltd", "PEARL BEVERAGES LTD"],
        3: ["Nile Grain Millers Ltd", "Nile Grain Mills", "nile grain millers"], 4: ["Savannah Oils and Spices", "Savanna Oils & Spices", "Savannah Oils"],
        5: ["Lakeview Wholesalers", "Lake View Wholesale", "LAKEVIEW WHOLESALE"], 6: ["Crunch Foods", "Crunch Foods Uganda Ltd", "crunch foods uganda"],
        7: ["Sunrise Foods", "Sunrise Foods Limited", "SUNRISE FOODS LTD"], 8: ["Cleanhome Distributors", "Clean Home Distributors", "CleanHome Distr."],
        9: ["Glow Personal Care", "GLOW PERSONAL CARE LTD", "Glow Personal Care Limited"], 10: ["MamaCare Health", "Mama Care Health Supplies", "MAMACARE HEALTH SUPPLIES"],
        11: ["Kampala Cash and Carry", "KCC Wholesale", "Kampala Cash & Carry Ltd"], 12: ["Eastern Imports", "EASTERN IMPORTS LTD", "Eastern Imports Limited"]}
sup_name = dict(zip(sup.supplier_id, sup.supplier_name))
mrows = []
for i, p in prod.iterrows():
    cat = p.category; s = sup_name[p.supplier_id]
    if rng.random() < .18: cat = rng.choice(CATV[cat]); count("master_category_variant", 1)
    if rng.random() < .35: s = rng.choice(SUPV[p.supplier_id]); count("master_supplier_variant", 1)
    pack = rng.choice([str(p.pack_size), f"x{p.pack_size}", f"{p.pack_size}pcs", f"Box of {p.pack_size}"]) if rng.random() < .3 else int(p.pack_size)
    cst, prc = int(p.unit_cost), int(p.unit_price)
    if rng.random() < .03: cst, prc = prc, cst; count("master_cost_price_swapped", 1)
    cst_v = rng.choice([cst, f"UGX {cst:,}", f"{cst:,}/="]) if rng.random() < .25 else cst
    if rng.random() < .02: cst_v = None; count("master_cost_blank", 1)
    prc_v = None if rng.random() < .02 else prc
    if prc_v is None: count("master_price_blank", 1)
    shelf = None if rng.random() < .10 else int(p.shelf_life_days)
    code = p.product_code
    mrows.append([code, p["product_name"], cat, pack, cst_v, prc_v, s, shelf])
dups = []
for i in rng.choice(len(mrows), 12, replace=False):
    r_ = list(mrows[i]); r_[0] = r_[0].lower() + " "; r_[1] = r_[1].upper()
    if rng.random() < .4: r_[4] = (int(prod.unit_cost[i]) if isinstance(r_[4], (int, float)) else None)
    if r_[4] is not None and rng.random() < .35: r_[4] = int(r_[4] * 1.12) if isinstance(r_[4], (int, float)) else r_[4]
    dups.append((i, r_))
count("master_duplicate_rows", len(dups))
for k, (i, r_) in enumerate(sorted(dups, key=lambda x: -x[0])):
    mrows.insert(i + 1 + (k % 2), r_)
wb = Workbook(); ws = wb.active; ws.title = "Products"
ws["A1"] = "GREEN VALLEY GROCERS - STOCK LIST (updated by shop manager)"; ws["A2"] = "Please do not edit column A"
ws.append([]); hdr = ["Code", "Product Name", "Category", "Pack Size", "Unit Cost", "Selling Price", "Supplier", "Shelf Life (days)"]
ws.append(hdr)
for r_ in mrows: ws.append(r_)
ws.append([]); ws.append(["TOTAL ITEMS", len(mrows)])
w2 = wb.create_sheet("Old Codes"); w2.append(["Old Code", "New Code", "Changed on"])
for i, oc in OLD.items(): w2.append([oc, codes[i], "01/03/2025"])
wb.save(RAW / "product_master.xlsx")
sup.rename(columns={"supplier_id": "Supplier ID", "supplier_name": "Supplier Name", "city": "City", "lead_time_days": "Lead Time (days)",
                    "payment_terms_days": "Payment Terms (days)", "delivery_days": "Delivery Days"}).to_csv(RAW / "suppliers.csv", index=False)
count("renumbered_products", len(OLD))
pd.Series(MESS).rename("rows_affected").to_csv(DOCS / "generator_mess_counts.csv", header=True)

ap = argparse.ArgumentParser(); ap.add_argument("--truth"); a = ap.parse_args()
if a.truth:
    t = prod[["product_code", "product_name", "category", "supplier_id", "pack_size", "unit_cost", "unit_price", "avg90_true", "end_stock_true", "is_low_true"]].copy()
    t["sales_units_2025"] = SALES.sum(axis=1)
    t.to_csv(a.truth, index=False)
w = AVG90.copy()
cov = END / np.where(AVG90 > 0, AVG90, np.nan)
print(f"raw movement rows: {len(out):,}   products: {len(prod)}   below 14 days: {int(((cov < 14) & (AVG90 > 0)).sum())}")
print("dairy cover:", round(END[prod.category == 'Dairy & Eggs'].sum() / AVG90[prod.category == 'Dairy & Eggs'].sum(), 2))
