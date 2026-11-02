# Inventory & Reorder Analysis: which products are about to run out?

**Shop:** Green Valley Grocers (invented), Kampala · **Data:** 1 Jan - 31 Dec 2025 · **Money:** UGX
**Tools:** Excel · MySQL · Python (pandas) · Tableau Public
**Author:** Rodney J. Mulondo, RJ Analytics

> The shop data is synthetic. I generated it myself (`python/01_generate_data.py`) and deliberately made it messy, the way real exports from a till and a stock sheet look. Because I know the truth behind the mess, I can check that my cleaning put everything back correctly.

---

## 1. The brief

The owner has 300 products and no clear answer to two questions:

1. **Which products will run out soon?**
2. **Where is cash sitting on the shelf doing nothing?**

I measured both with one number: **days of cover** = stock on hand ÷ average daily sales over the last 90 days (3 Oct - 31 Dec 2025).

My rules (all are settings you can change):

| Rule | Value |
|---|---|
| Minimum cover | **14 days** (below = "Below minimum") |
| Overstock | **more than 35 days** of cover |
| Recent sales window | last 90 days |
| Safety stock | 1.65 × daily sales std. deviation × √lead time (about 95% service) |
| Reorder point | avg daily sales × lead time + safety stock |
| Order target | 21 days of cover, capped at 80% of shelf life |

## 2. What is in this folder

```
data/raw/        the messy files exactly as "exported" (never edited)
data/clean/      cleaned products, suppliers and stock movements
data/output/     every result table (CSV) + tableau_inventory_data.xlsx
python/          01 generate -> 02 clean -> 03 analyse -> 04 Excel -> 05 charts
sql/             01 tables, 02 load, 03 analysis queries (MySQL 8)
excel/           inventory_reorder_workbook.xlsx (live formulas)
tableau/         TABLEAU_GUIDE.md (build steps for Tableau Public)
images/          dashboard_preview.png, cleaning_issues.png, lead_time_risk.png
docs/            cleaning_log.csv, data_dictionary.md, portfolio_site_text.md
```

## 3. Step 1: Look at the raw data before touching it

Three files: `product_master.xlsx` (the Excel stock list), `suppliers.csv`, `stock_movements_raw.csv` (116,426 rows: opening stock, deliveries, till sales, adjustments).

I loaded everything **as text** first so pandas would not quietly "fix" things, then wrote down what I saw:

- Title rows above the header and a total line under the data
- Same product listed twice (code in lowercase or with a trailing space)
- Costs and pack sizes typed as text: `UGX 3,200`, `3,200/=`, `x12`, `Box of 12`
- Cost and price typed in the wrong columns for some products
- Category and supplier spelled many ways (`Dairy`, `House hold`, `KCC Wholesale`)
- Dates in four formats (dd/mm/yyyy, d-Mon-yy, ISO with time, Excel serial numbers) and a few typed as 2052
- Movement types spelled many ways (`POS Sale`, `GRN`, `B/F`)
- Product codes in lowercase, with spaces, missing the hyphen, letter O for zero, old pre-March codes, or blank
- Whole rows exported twice
- Receipts counted in cartons instead of units; sales negative on the old till and positive on the new one
- Receipts with no unit cost; shelf life blank

## 4. Step 2: Cleaning (`python/02_clean_data.py`)

I never edit the raw files. Every fix is a step in the script, and each step writes a **count** to `docs/cleaning_log.csv`, so I can say exactly what I changed. Key counts:

| Step | Problem | Rows fixed |
|---|---|---|
| B1 | Title rows / total line removed | 4 |
| B2 | Duplicate product listings (code/name case) | 12 |
| B3 | Pack size text → number | 79 |
| B3 | Unit cost text → number | 84 |
| B4 | Cost and price swapped (price < cost) | 8 |
| B5 | Category spellings | 57 |
| B6 | Supplier spellings (fuzzy match, cutoff 0.7) | 98 |
| B7 | Shelf life blank (filled from category median) | 39 |
| C2 | Movement rows exported twice | 1,720 |
| C3 | Dates in 4 formats + year typed 2052 | 34,417 + 17,172 + 9,112 + 2,289 + 12 |
| C4 | Movement type spellings | 94,341 |
| C5 | Product codes repaired (case/space/hyphen, old, O-for-0, blank by description) | 10,270 + 931 + 329 + 325 |
| C5 | Unmatched "Misc item" rows set aside | 10 |
| C6 | Cartons → units | 3,366 |
| C6 | Negative sales → positive | 45,395 |
| C7 | Receipts with no cost (filled with the product's median receipt cost) | 332 |
| C8 | Free-text adjustment notes → reasons | 967 |

**Result:** 114,696 clean movement rows. The 1,720 duplicates plus 10 unmatched rows account for the difference from 116,426 raw rows.

**Checks at the end of the script** (they stop the script if they fail):
- Running stock never goes below zero for any product (0 products fail)
- All 300 products match the generator's truth file

**Excel equivalent:** B3/B5/B6 are Find & Replace + TRIM/UPPER/VALUE; C2 is Remove Duplicates; C3 is DATEVALUE and a helper column; C5 is a VLOOKUP against the Old Codes sheet. Python does it in seconds on 116k rows, where Excel would be slow.

## 5. Step 3: The MySQL model (`sql/`)

Three tables: `suppliers`, `products` (FK → suppliers), `stock_movements` (FK → products).

The key design choice is a **ledger**: I never store "current stock". Stock = the sum of signed movements (opening + receipts − sales ± adjustments). Any date's stock can be rebuilt.

`03_analysis_queries.sql` has 12 queries, all reading from one view `vw_stock_position` (CTEs + window functions):

| Query | Question |
|---|---|
| Q1 | How many products are in each status? |
| Q2 | Which need ordering, most urgent first? |
| Q3 | Days of cover by category |
| Q4 | Cash tied up in overstock |
| Q5 | Which are below the lead-time reorder point? |
| Q6 | ABC classes (window function running share) |
| Q7 | A-class products that are below minimum |
| Q8 | Shrinkage by category and reason |
| Q9 | Month-end stock value (recursive calendar CTE) |
| Q10 | Stock turnover and days of inventory |
| Q11 | Supplier view |
| Q12 | What if the minimum were 7, 10, 14, 21, 28 days? |

> **Honest note:** I did not have a MySQL server in my build environment. I tested the queries on SQLite through a small compatibility shim and confirmed every result equals the Python output. Run them in MySQL Workbench and the numbers should match; if one doesn't, check the `LOAD DATA` path in `02_load_data.sql` first.

## 6. Step 4: Analysis (`python/03_inventory_analysis.py`)

Same logic as the SQL, in pandas, to cross-check. Outputs are in `data/output/`.

- **Days of cover** per product → status: Below minimum / OK / Overstocked / No recent sales
- **Reorder point & safety stock** per product
- **ABC**: sort by 2025 sales value; A = first 80% (105 products), B = next 15% (101), C = last 5% (94)
- **Shrinkage** by reason, valued at cost
- **Turnover** = 2025 COGS ÷ average month-end stock value

## 7. Step 5: Excel workbook (`excel/`)

`inventory_reorder_workbook.xlsx` has live formulas, so the owner can change the minimum days and watch the counts move. Sheets: Summary, Settings, Stock_Position, Category_Cover, Priority_List, Monthly_Stock, Shrinkage. Blue cells are inputs. I recalculated the file in LibreOffice and checked it against Python: Summary shows 27 below minimum and the Priority_List order cost is UGX 90,836,400.

## 8. Step 6: Visualisation

`images/dashboard_preview.png` is a **Python mock-up** of the dashboard I would build in Tableau. `tableau/TABLEAU_GUIDE.md` has the step-by-step build. Colours: **red** = below minimum, **brass** = overstock, **blue** = OK.

## 9. What I found

| Headline | Number |
|---|---|
| Products below the 14-day minimum | **27 of 300 (9.0%)** |
| ...of which Dairy & Eggs | **17** (dairy cover is only **9.0 days** overall) |
| ...of which A-class (top 80% of sales) | **17** |
| Will run out *before* a delivery can arrive | **2** (Lakeview noodles, Lakeview soup mix: 6-day lead time) |
| Drinks / Grains cover | **57.4 / 58.0 days** |
| Overstocked products | **153** |
| Cash in overstock | **UGX 103.5M**, about 77% in Drinks and Grains |
| Order cost to bring all 27 up to 21 days | **UGX 90.8M** (10,230 units) |
| Stock turnover | **12.1×** a year (30 days of inventory) |
| Shrinkage | **UGX 65.0M** = 1.18% of COGS; **Expiry UGX 31.6M** is about half of it |
| Dairy shrinkage rate | **2.38%** of COGS vs 0.2-0.6% elsewhere |
| No sales in the last 90 days | 6 products, UGX 5.9M of stock |

### Recommendations
1. **Order the 27 now**, dairy first. Start with the A-class items, and place the two Lakeview orders today because they cannot arrive in time.
2. **Fund it by pausing Drinks and Grains orders.** The excess (UGX 103.5M) is bigger than the UGX 90.8M needed, so no new cash is required. Golden Mill Maize Flour 5kg alone holds UGX 12.9M of excess.
3. **Order dairy in smaller, more frequent batches.** Dairy sells fast and expires fast; both too little and too much hurt.
4. **Use the lead-time reorder point as a second alarm.** The 14-day rule flags 27 products, but only 7 are below their own reorder point. The 14-day rule is a blunt flat threshold: it ignores how long each supplier takes to deliver, so I use both signals together.
5. **Review the 6 no-sales products** (delist, discount, or return).

## 10. Limits (be honest in interviews)

- Synthetic data: the patterns were built in, so this shows my method, not a real discovery.
- 90-day average ignores trend and the December peak; sales in Dec were higher, so true cover may be shorter.
- The 14/35-day thresholds are my judgement. `minimum_days_sensitivity.csv` shows the effect: 7 days → 16 products, 14 → 27, 21 → 44, 28 → 99.
- Suggested order quantities ignore supplier minimums and pack rounding beyond whole units.
- Not forecasting: this project is about stock position, not demand prediction (see Project 1 for forecasting).

## 11. Run it yourself

```bash
pip install -r requirements.txt
python python/01_generate_data.py      # optional: rebuilds data/raw
python python/02_clean_data.py
python python/03_inventory_analysis.py
python python/04_build_excel_workbook.py
python python/05_charts_and_exports.py
```

The Excel script writes formulas without values. Open the file in Excel (it calculates on open), or recalculate with LibreOffice: `soffice --headless --convert-to xlsx --outdir out excel/inventory_reorder_workbook.xlsx`.

For SQL: run `01_create_tables.sql`, edit the folder path in `02_load_data.sql`, load, then run `03_analysis_queries.sql` (MySQL 8 or later).
