<div align="center">

# Project 1 · Retail sales: what drives sales, and what comes next

**Which products and months bring in the most sales, and how much should the store expect in the next six months?**

`Excel` · `MySQL` · `Python (pandas)` · `Tableau`

![Dashboard preview](images/dashboard_preview.png)

</div>

> All data in this project is synthetic. I generated it to look like a real, messy till export, so every step below (including the cleaning) is real work on realistic mess. The generator is in `python/01_generate_data.py`.

## The result in 30 seconds

| | |
|---|---|
| Sales 2025 | **1.19M** from **8,400** completed orders (average order 142) |
| Growth vs 2024 | **+17.9%** (some of this is price rises, see limits) |
| What sells | Groceries + Household = **61.6%** of sales. Cooking oil is the single biggest product (8.6%) |
| When it sells | November + December = **23.9%** of the year. December (155k) is more than double February (71k) |
| Which days | Friday and Saturday sell **54% more per day** than the other five days |
| Forecast Jan–Jun 2026 | **591k** (each month ±4% or so), tested on Jul–Dec 2025 with a **3.3%** average error |

## Contents

1. [The brief](#1-the-brief)
2. [What is in this folder](#2-what-is-in-this-folder)
3. [Step 1: Look at the raw data](#3-step-1-look-at-the-raw-data)
4. [Step 2: Clean it](#4-step-2-clean-it)
5. [Step 3: Model it in MySQL](#5-step-3-model-it-in-mysql)
6. [Step 4: Analyse it with SQL](#6-step-4-analyse-it-with-sql)
7. [Step 5: Forecast](#7-step-5-forecast-january-to-june-2026)
8. [Step 6: Visualise in Tableau](#8-step-6-visualise-in-tableau)
9. [Insights and recommendations](#9-insights-and-recommendations)
10. [Limits, and what I would do next](#10-limits-and-what-i-would-do-next)
11. [Run it yourself](#11-run-it-yourself)

---

## 1. The brief

A small retail store in Kampala sells groceries, household goods, drinks, personal care, dairy and snacks. The owner exports orders from the till system into a spreadsheet and has never looked at them properly. They asked me three things:

1. Which **products** and which **months** bring in the most sales, so promotions go where they matter?
2. Do the **promotions** they already run actually lift sales?
3. How much should they **expect to sell from January to June 2026**, so they can plan stock and cash?

What I was given: a till export covering 2024 and 2025 (17,446 rows), a product list, a customer list and the promotion calendar.

How I decided what counts as a sale: **only orders with status Completed**. Cancelled and returned orders are kept in the data (I report their rate) but are never added to sales.

## 2. What is in this folder

```text
01-retail-sales-forecast/
├── README.md                    <- this guide
├── data/
│   ├── raw/                     <- the messy exports, exactly as "received"
│   ├── clean/                   <- the cleaned tables (these load into MySQL)
│   └── output/                  <- analysis results, forecast, and Tableau files
├── python/
│   ├── 01_generate_data.py      <- creates the synthetic messy data
│   ├── 02_clean_data.py         <- cleaning, with a counted log of every fix
│   ├── 03_analysis_and_forecast.py
│   └── 04_charts_and_exports.py <- preview charts + Tableau workbook
├── sql/
│   ├── 01_create_tables.sql     <- the data model (keys and relationships)
│   ├── 02_load_data.sql
│   └── 03_analysis_queries.sql  <- 11 queries
├── tableau/TABLEAU_GUIDE.md     <- how I built and published the dashboard
├── docs/                        <- data dictionary, cleaning log, site wording
└── images/
```

My workflow: **look in Excel, fix with Python, store in MySQL, forecast in Python (and check it in Excel), show in Tableau.**

---

## 3. Step 1: Look at the raw data

Before changing anything I opened `sales_orders_raw.csv` in Excel and just looked. I turned on filters and checked each column's drop-down list. That gave me my list of problems. Here are real rows from the file:

| Order ID | Order Date | Cust ID | Product | Category | Qty | Unit Price | Discount | Total | Payment | Channel |
|---|---|---|---|---|---|---|---|---|---|---|
| ORD-2025-06754 | 13/11/2025 | C0431 | ` Sanitary Pads 16pk` | Personal-Care | 1 | 17.49 | 0 | 17.49 | Mobile Money | In-store |
| ORD-2024-00792 | 2024-02-16 | C1458 | Beans 2kg | Groceries | 4 | *(blank)* | 0% | 162.6 | Cash | In-store |
| ORD-2024-02355 | May 15, 2024 | C1308 | Posho 10kg | Groceries | 3 | *(blank)* | 0% | 243.93 | Cash | In-store |
| ORD-2024-03464 | 16/07/2024 | **1352** | Maize Flour 2kg | Groceries | 5 | 30.33 | *(blank)* | 151.65 | Card | In-store |
| ORD-2025-00258 | 14-Jan-2025 | C1748 | Energy Drink 4pk | Beverages | 9 | 30.77 | *(blank)* | 276.93 | Mobile Money | WhatsApp |

Then I used a pivot table on each text column to see every spelling in use. That is how I found things like five spellings of "Groceries" and six of "Mobile Money".

### My checklist of problems (what I found in the first look)

| # | Problem | Example |
|---|---|---|
| 1 | Five date formats in one column | `2025-03-04`, `04/03/2025`, `4-Mar-2025`, `March 4, 2025`, `45720` (Excel serial) |
| 2 | Repeated rows | the same order twice |
| 3 | Order IDs in different formats | `ORD-2025-00123`, `ord-2025-00123`, `ORD 2025-00123` |
| 4 | Category spelled many ways, some blank | `Grocery`, `Grocries`, `Drinks`, `Home & Household` |
| 5 | Product name/code in mixed case or blank | `gro004`, ` rice 5kg ` |
| 6 | Numbers stored as text | `3 pcs`, `$45`, `1,250.00` |
| 7 | Discount in three styles | `10%`, `10`, `0.10`, blank |
| 8 | Missing unit price, quantity or total | blanks |
| 9 | Unit price with an extra zero | rice at 1,120 instead of 112 |
| 10 | Test orders typed by staff | `TEST-001`, product `TEST ITEM`, zero value |
| 11 | Customer ID in many formats or blank | `C0012`, `c0012`, `12`, `C-0012`, `N/A`, `walk-in` |
| 12 | Payment / channel / status spelled many ways | `MM`, `momo`, `Done`, `Canceled` |

---

## 4. Step 2: Clean it

Script: `python/02_clean_data.py`. Output: `data/clean/*.csv` and a **cleaning log** (`docs/cleaning_log.csv`) that counts how many rows each fix touched.

![Biggest problems found](images/cleaning_issues.png)

### My three rules

1. **Never change or delete anything silently.** Every fix writes a line in the log with a count.
2. **Keep the raw files untouched.** The script reads `data/raw` and writes to `data/clean`.
3. **Stop the script if something looks wrong.** I added `assert` checks so a bad result cannot slip through. (They caught a real mistake: one spelling, `Home & Household`, was missing from my category list, and the script stopped until I added it.)

### The steps, in order, with what each one did

| Step | What I did | Rows affected |
|---|---|---|
| **Load as text** | Read every column as text so pandas cannot guess types and hide problems | all 17,446 |
| **Tidy names and spaces** | Column names to `snake_case` (`Cust ID` → `customer_id`); stripped spaces from every text cell | 2,669 cells |
| **Remove test orders** | Dropped rows with a `TEST` ID or product `TEST ITEM` | 14 |
| **Fix order IDs, drop duplicates** | Made every ID `ORD-YYYY-NNNNN`, then kept the first row for each ID | 462 reformatted, **589 duplicates removed** |
| **Fix dates** | Tried each known format in turn and converted to one real date. Slashes are read as **day/month** (Uganda). Excel serial numbers: days since 30 Dec 1899 | 8,483 non-standard dates |
| **Standardise status** | `Done`, `COMPLETED`, `Canceled` → Completed / Cancelled / Returned | 2,014 |
| **Use the product table as the source of truth** | Fixed lowercase codes (802); looked up missing codes from the product name (429); replaced names with the official name (988); mapped 33 category spellings to 6 and filled blanks from the product table (2,233 + 456) | see left |
| **Numbers stored as text** | Removed `$`, commas and `pcs` | 184 quantities, 637 prices |
| **Discount** | `10%`, `0.10` → `10` ; blank → `0` | 3,760 |
| **Price outliers** | A price more than 5x the product's usual price was treated as an extra-zero typo, set to missing, then re-estimated | 101 |
| **Missing prices** | Filled with the **median price of that product in the same month** (prices drift upwards through the year, so this is better than one overall price) | 516 |
| **Missing quantity** | Worked out as `total / (price x (1 - discount))` | 304 |
| **Quantity and total both missing** | Used the product's usual quantity and flagged the row `estimated_row = True` | 8 (6 in 2025) |
| **Missing totals** | Calculated `quantity x price x (1 - discount)` | 329 |
| **Customer IDs** | All to `C0012` format. Blank / `N/A` / `walk-in` → `WALK-IN` (the sale is kept, there is just no customer history) | 1,947 reformatted, 2,073 walk-ins |
| **Payment, channel** | Mapped to Cash / Mobile Money / Card and In-store / WhatsApp / Online | 2,996 and 2,591 |
| **Add helper columns** | `year`, `month`, `month_start`, `day_of_week`, `is_sale`, `is_promo` for easy grouping later | all |

### Checks before I trusted the result

- Order IDs are unique, no blank cells remain, all dates fall in 2024–2025.
- **Completed orders in 2025: 8,400** (the number I expected) and 7,490 in 2024.
- Each order's total matches `quantity x price x (1 - discount)` within 5%. I got 0 mismatches.
- Category in each order agrees with the product table.
- I also compared the cleaned file against the "true" values the generator knows. Every date and category matched, and total sales were within 0.03% of the truth. Only the 6 quantities I had to estimate were slightly off. A real analyst cannot do this last check, but it tells me the method works.

### Judgement calls I would explain in an interview

- **Day/month dates.** `04/03/2025` is 4 March in Uganda. If the export came from a US system it would be 3 April, so I would first ask the shop how the till formats dates.
- **Kept the reported total over my calculated one** when both existed, since the total is what the customer actually paid.
- **Median price** to fill gaps rather than the average, because a few typos would drag an average up.
- **Walk-ins stay in the data.** Dropping them would remove 12.8% of orders from the sales numbers.

### The same fixes in Excel

If I had to do this with no Python, these are the Excel tools for each fix:

| Fix | Excel |
|---|---|
| Spaces | `=TRIM(A2)` |
| Mixed case | `=UPPER(A2)` / `=PROPER(A2)` |
| Duplicates | Data > Remove Duplicates (on the Order ID column) |
| Date text | Data > Text to Columns > Date, or `=DATEVALUE()`; Excel serials: format the cell as a date |
| Category spellings | Find & Replace, or a small mapping table + `=XLOOKUP(A2, map[wrong], map[right])` |
| Missing category | `=XLOOKUP(code, products[code], products[category])` |
| Text numbers | `=VALUE(SUBSTITUTE(SUBSTITUTE(A2,"$",""),",",""))` |
| Blank cells | Home > Find & Select > Go To Special > Blanks |
| Totals check | `=ABS(J2 - G2*H2*(1-I2/100)) > 0.05*J2` |

---

## 5. Step 3: Model it in MySQL

Files: `sql/01_create_tables.sql`, `sql/02_load_data.sql`.

A single flat table would repeat each product's name, category and price on thousands of rows, and typos could creep back in. So I split the data into four tables and linked them:

```text
 products (1) ───< orders >─── (1) customers        promotions (look-up by date / code)
 PK product_code   PK order_id    PK customer_id      PK promo_code + start_date
                   FK product_code
                   FK customer_id
```

- A **primary key** (PK) identifies each row and cannot repeat.
- A **foreign key** (FK) must match a primary key in another table. If someone tries to load an order for a product that does not exist, MySQL refuses it. That is data cleaning that keeps working after I stop.
- The cleaning step labelled unnamed buyers `WALK-IN`. I added one `WALK-IN` row to `customers` so the foreign key is satisfied.
- Each column has the right type (`DATE`, `DECIMAL(12,2)` for money, `TINYINT(1)` for yes/no) and I added indexes on `order_date` and `category` because most queries filter on them.

Load order matters: parents first (`products`, `customers`, `promotions`), then `orders`.

After loading, the check query at the bottom of `02_load_data.sql` should show 8,400 completed orders for 2025 and 7,490 for 2024.

---

## 6. Step 4: Analyse it with SQL

File: `sql/03_analysis_queries.sql` (11 queries). The main ones, and what they showed:

| Query | Question | Technique | Answer |
|---|---|---|---|
| Q1 | Sales, orders and average order by month | `GROUP BY`, `SUM`, `AVG` | Jan 2025 79k → Dec 2025 155k |
| Q2 | Growth vs the same month last year | `LAG() OVER (PARTITION BY month ORDER BY year)` | +17.9% for the year: about +8% in Jan–Feb, 12–24% in most other months, and +37% in June (June 2024 was weak) |
| Q3 | Share of sales by category | `SUM() OVER ()` for the total | Groceries 39.0%, Household 22.6%, Beverages 14.5%, Dairy 10.1%, Snacks 7.0%, Personal care 6.9% |
| Q4 | Category by month | `SUM(CASE WHEN ...)` | Groceries jump from 44.9k (Oct) to 62.7k (Dec) |
| Q5 | Which products matter most (ABC) | running total with a window function | 30 of 56 products make 80% of sales (class A) |
| Q6 | Which days are busiest | two-step `GROUP BY` (total per date, then average per weekday) | Sat 4.6k, Fri 4.1k, others 2.6k–3.0k |
| Q7 | Do promotions lift sales? | recursive calendar + `LEFT JOIN` + `EXISTS` | Median +13% per day (details below) |
| Q8 | Cancelled and returned rate | `SUM(status = ...)` | 3.7% cancelled, 2.2% returned |
| Q9 | Sales by customer area | `JOIN` customers | Ntinda is the biggest named area |
| Q10 | Data quality checks | `LEFT JOIN ... IS NULL`, `UNION ALL` | all zero |
| Q11 | A flat view for Tableau | `CREATE VIEW` with a `JOIN` | one row per order |

**Q7 in more detail.** A day counts as a "promo day" if it falls inside any promotion window. To avoid mixing in the November–December rise, I compared promo days with normal days **in the same month**:

| Month | Normal day | Promo day | Uplift |
|---|---|---|---|
| Jan (New Year, Back to School) | 2,221 | 2,620 | +18% |
| Feb (Back to School) | 2,449 | 2,924 | +19% |
| Apr (Easter) | 2,749 | 3,034 | +10% |
| Jun (Heroes Day weekend) | 2,917 | 4,882 | +67% |
| Oct (Independence week) | 3,402 | 3,840 | +13% |
| Nov (Black Friday) | 4,361 | 4,202 | -4% |
| Dec (Christmas sale) | 4,806 | 5,203 | +8% |

The **median uplift is 13%**. June looks huge only because the promotion is a four-day weekend, and weekends sell more anyway. Black Friday did nothing, because the rest of November was already busy. These promotions give 8–15% off, so a 13% sales lift may barely pay for the discount. I cannot say more without product costs.

I checked my SQL by recomputing the same numbers in pandas (`python/03_analysis_and_forecast.py`). Monthly totals, category shares, ABC classes and promo uplift all matched.

---

## 7. Step 5: Forecast January to June 2026

Script: `python/03_analysis_and_forecast.py`.

### Why a simple method

I have 24 months of history, which is only two seasonal cycles. That is too little for complex models, and I want something I can explain to a shop owner and rebuild in Excel. My method:

> **forecast for a month = same month last year × growth rate**

where the growth rate is total sales over the last 12 months divided by the 12 months before.

### Testing it: the backtest

A forecast is only worth trusting if it has been tested on data it did not see. So I pretended it was the end of June 2025, forecast July to December 2025, and compared with what actually happened. I tried four methods:

![Backtest](images/backtest_comparison.png)

| Method | Average error (MAPE) | Bias |
|---|---|---|
| 1. Repeat June every month | 14.9% | -14.4% (too low) |
| 2. 3-month moving average | 19.7% | -19.7% (too low) |
| 3. Same month last year | 14.4% | -14.4% (too low) |
| **4. Same month last year × growth** | **3.3%** | **+2.1%** |

Methods 1–3 ignore the November and December surge or the growth, so they badly under-forecast. Method 4 is clearly best. (MAPE = average of |forecast − actual| / actual.)

| Month | Actual | Forecast (method 4) |
|---|---|---|
| Jul 2025 | 93,965 | 95,981 |
| Aug | 99,208 | 105,999 |
| Sep | 102,305 | 98,611 |
| Oct | 108,538 | 112,761 |
| Nov | 129,727 | 131,199 |
| Dec | 154,945 | 158,000 |

### The forecast

I re-fitted the method on all 24 months. The growth rate is 17.9% (2025 sales ÷ 2024 sales).

| Month | Forecast | 80% range | Same month 2025 |
|---|---|---|---|
| Jan 2026 | 92,933 | 88,837 – 97,029 | 78,813 |
| Feb | 83,645 | 79,959 – 87,332 | 70,937 |
| Mar | 98,399 | 94,063 – 102,736 | 83,449 |
| Apr | 99,920 | 95,517 – 104,324 | 84,739 |
| May | 103,839 | 99,262 – 108,415 | 88,062 |
| Jun | 112,452 | 107,496 – 117,408 | 95,367 |
| **Total** | **591,189** | | 501,366 |

**The range.** I took the spread of the percentage errors in the backtest (3.4%) and used ±1.28 × that, which covers roughly 80% of outcomes. With only six test months this is a rough guide, not a precise guarantee.

**A cautious scenario.** The backtest over-forecast by 2%, because growth slowed in the second half of 2025 (16.9%, against 19.3% in the first half). So I also report a cautious forecast using the more recent 16.9% growth: **586k** for the six months. I would give the owner both and tell them to plan stock around the cautious number.

### Doing the same in Excel

1. Put monthly sales in a column (24 rows).
2. Growth: `=SUM(last 12 months) / SUM(previous 12 months)`.
3. Forecast Jan 2026: `=value for Jan 2025 * growth`. Fill down for six months.
4. Backtest: do the same with data up to June 2025, then `=ABS(forecast-actual)/actual` for each month and average.

---

## 8. Step 6: Visualise in Tableau

Full steps, calculated fields and publishing instructions: **[tableau/TABLEAU_GUIDE.md](tableau/TABLEAU_GUIDE.md)**.

In short:

1. Export the final tables from the clean data (`data/output/tableau_data.xlsx`). Tableau Public cannot connect to MySQL, so it reads this workbook.
2. Build five worksheets: KPI tiles, monthly sales with forecast, category share, busiest days, promotion effect.
3. Combine them into one 1200 × 800 dashboard.
4. Publish with **File > Save to Tableau Public** and paste the link into the portfolio site and the repo README.

Design choices: one blue for the thing to look at, grey for context, brass for the forecast. Every chart title states the finding ("Friday and Saturday are the busiest days") rather than just naming the chart. Every bar has its value on it, so nobody has to read an axis.

---

## 9. Insights and recommendations

1. **Plan the year around November and December.** They bring 24% of annual sales in two months, and December is 2.2× February. Groceries, beverages and snacks rise most. Order stock in October and book extra staff for the last two weeks of December.
2. **Protect the products that matter.** 30 of 56 products make 80% of sales, led by cooking oil, rice, sugar and posho. Never let these run out, especially before December.
3. **Staff and stock for Friday and Saturday.** They sell 54% more per day than the other days. Deliveries should arrive by Thursday.
4. **Rethink Black Friday.** The sales lift was no better than normal days in an already busy month, while the discount is the biggest of the year (15%). Smaller, earlier promotions (Back to School, Easter) gave better lifts. Next step is to check margin before changing anything.
5. **Expect January to be slow.** January and February are the two lowest months of the year (79k and 71k). The forecast for January 2026 is 93k, still below November 2025's 130k, so do not carry December stock levels into January.
6. **Plan for about 591k in January to June 2026**, or 586k if growth keeps slowing. Use the 80% ranges for cash planning.
7. **Fix the data at the source.** 49% of dates were not in the standard format, 12.8% of orders have no customer, and about one in six category labels was missing or misspelt. A dropdown for category and a required customer field at the till would save hours and allow customer analysis.

## 10. Limits, and what I would do next

- **Synthetic data.** Real stores have messier patterns: stock-outs, power cuts, price changes at different times for different products.
- **Growth includes price rises.** Prices went up about 4% between the two years, so volume growth is lower than 17.9%. I do not have a clean way to separate the two without price indexes.
- **Two years of history.** The seasonal pattern is based on only two Decembers. A third year would make the forecast more stable.
- **No costs.** I can say what sells, not what makes profit. Margin data would change the promotion and ABC conclusions.
- **Promo effect is a comparison, not an experiment.** Promotions are scheduled near busy periods, so some of the lift may be timing.
- **One total forecast.** I did not forecast each category. That is the natural next step, along with a seasonal model such as Holt-Winters once I have a third year of data.

## 11. Run it yourself

```bash
pip install -r requirements.txt

python python/01_generate_data.py          # creates data/raw/*.csv  (messy)
python python/02_clean_data.py             # creates data/clean/*.csv + docs/cleaning_log.csv
python python/03_analysis_and_forecast.py  # creates data/output/*.csv
python python/04_charts_and_exports.py     # creates images/*.png + data/output/tableau_data.xlsx
```

The random seed is fixed, so you get the same numbers I quote here.

For MySQL 8: run `sql/01_create_tables.sql`, then `sql/02_load_data.sql` (check the file paths and `local_infile` note inside), then `sql/03_analysis_queries.sql`.

---

<div align="center"><sub>Rodney J. Mulondo · RJ Analytics · Kampala, Uganda · Synthetic data for portfolio purposes</sub></div>
