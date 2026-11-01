<div align="center">

# Project 2 · Finance: where costs ran over budget, and what revenue to expect next

**Where did spending go over budget in 2025, and how much revenue can the business expect from January to June 2026?**

`Excel` · `Python (pandas)` · `Tableau`

![Dashboard preview](images/dashboard_preview.png)

</div>

> All data in this project is synthetic. I generated three years of monthly accounts for an invented Kampala shop, "Nile View Traders", and made them as messy as the spreadsheets small businesses really keep. Every step below, including the cleaning, is real work on that mess. The generator is `python/01_generate_data.py`.

## The result in 30 seconds

| | |
|---|---|
| Revenue 2025 | **4.80M**, up 9.9% on 2024 and 2.1% above budget |
| Operating costs vs budget | **+1.8%** (1,628,783 spent against 1,600,000 budgeted, so 28,783 over) |
| Where the overspend is | **Transport +6.2%** and **Marketing +4.5%** are the biggest overspends and together make up **79%** of the net overspend |
| Profit | Operating profit 556,917 (11.6% of revenue), **0.9% below plan** even though revenue beat budget, because cost of sales grew faster than sales |
| Forecast Jan–Jun 2026 | **2.53M** (range 2.46M–2.59M), +11.6% on the same months of 2025; revenue eases in January and February, then recovers from March |
| Forecast accuracy | Tested on Jul–Dec 2025 using only earlier data: **1.6%** average error |

## Contents

1. [The brief](#1-the-brief)
2. [What is in this folder](#2-what-is-in-this-folder)
3. [Step 1: Look at the raw data](#3-step-1-look-at-the-raw-data)
4. [Step 2: Clean and combine it](#4-step-2-clean-and-combine-it)
5. [Step 3: Budget vs actual in Excel](#5-step-3-budget-vs-actual-in-excel)
6. [Step 4: Forecast revenue](#6-step-4-forecast-revenue-january-to-june-2026)
7. [Step 5: Visualise in Tableau](#7-step-5-visualise-in-tableau)
8. [Insights and recommendations](#8-insights-and-recommendations)
9. [Limits, and what I would do next](#9-limits-and-what-i-would-do-next)
10. [Run it yourself](#10-run-it-yourself)

---

## 1. The brief

The owner of a small trading business sells to walk-in customers (retail), to other shops (wholesale) and charges delivery fees (services). Every month the bookkeeper fills in a spreadsheet. The owner has three years of these and a budget for each year, but has never put them side by side. They asked:

1. **Where did we spend more than planned in 2025?**
2. **Is that a one-off or a habit?**
3. **How much revenue should we expect from January to June 2026?** (They want to plan cash and stock.)

What I was given: three Excel workbooks (2023, 2024, 2025) with one sheet per month, and one budget workbook.

Definitions I used throughout:

- **Revenue** = retail + wholesale + service income. **Cost of sales** = cost of goods sold. **Operating costs** = the 11 overhead lines (salaries, rent, transport, marketing and so on).
- **Variance = Actual − Budget.** For a cost, a **positive** variance means overspent.
- "Costs ran 1.8% over budget" refers to operating costs. Cost of sales moves with sales, so I look at it separately as a margin.

## 2. What is in this folder

```text
02-finance-budget-forecast/
├── README.md                       <- this guide
├── data/
│   ├── raw/                        <- the messy Excel files, as "received"
│   ├── clean/                      <- the cleaned tables
│   └── output/                     <- analysis results, forecast, Tableau files
├── python/
│   ├── 01_generate_data.py         <- creates the synthetic messy workbooks
│   ├── 02_clean_data.py            <- reads, reconciles and combines them
│   ├── 03_variance_and_forecast.py
│   ├── 04_build_excel_workbook.py  <- builds the Excel model (live formulas)
│   └── 05_charts_and_exports.py
├── excel/budget_vs_actual_and_forecast.xlsx   <- budget vs actual and the forecast model
├── tableau/TABLEAU_GUIDE.md        <- how I built and published the dashboard
├── docs/                           <- cleaning log, sheet inventory, data dictionary, site wording
└── images/
```

My workflow: **look in Excel, combine and clean in Python, analyse budget vs actual in Excel, forecast in Python and check it in Excel, show it in Tableau.**

---

## 3. Step 1: Look at the raw data

I opened every workbook and clicked through the sheets before touching anything. Three things stood out immediately: the sheets do not all look the same, the 2023 workbook is in different units, and each sheet carries its own totals.

**2023 workbook (layout A), March:**

| Account | Amount | Notes |
|---|---|---|
| *Amounts in thousands (UGX '000)* | | |
| INCOME | | |
| Sales - Retail | 176.2 | |
| Wholesale | 94.4 | est. |
| Delivery & service fees | `'27.8'` *(text)* | |
| Total Income | 298.4 | |
| COST OF SALES / Cost of sales - goods | 164 | |

**2024 workbook (layout B), March:** `Line Item | Group | Amount (UGX)`, for example `Electricity & water | Expenses | (blank)` and `Insurance premium | Opex | 0`.

**2025 workbook (layout B), March:** costs are negative and many amounts are text: `Retail Sales | Sales | UGX 197,035`, `Cost of Goods Sold | COGS | -196572`, `Transport | Expense | -222010`.

**Budget workbook:** one sheet per year, but the sheets are in the order FY2025, 2023 Budget, 2024, and the months run across the page instead of down.

### My checklist of problems

| # | Problem | Where |
|---|---|---|
| 1 | Two different layouts, with the header on row 5, 3 or 2 | all accounts workbooks |
| 2 | 2023 amounts are in **thousands**; the other years are in units | 2023 |
| 3 | Sheet names in many styles: `Jan`, `Sept`, `Mar 24`, `March 2024`, `2025-03` | all |
| 4 | **July 2023 sheet is empty** | 2023 |
| 5 | **October 2024 appears twice** (`Oct-24` and `Oct-24 (2)`) | 2024 |
| 6 | The same account named 3–4 ways (`Fuel/Transport`, `Transport costs`, `Transport & fuel`) | all |
| 7 | Costs shown as negatives in 2025, positive before | 2025 |
| 8 | Numbers stored as text (`UGX 197,035`, `'27.8'`) | all |
| 9 | Blank cells where a number should be | 2024, 2025 |
| 10 | Totals, subtotals and notes mixed in with the account rows | all |
| 11 | A budget "Total" column that does not match its months | budgets |
| 12 | Suspiciously large numbers (a retail figure ten times its neighbours) | 2023–2025 |

---

## 4. Step 2: Clean and combine it

Script: `python/02_clean_data.py`. Outputs: `data/clean/accounts_monthly_clean.csv` (36 months × 15 accounts = 540 rows), `monthly_summary.csv`, a **cleaning log** (`docs/cleaning_log.csv`) and a **sheet inventory** (`docs/sheet_inventory.csv`, showing what happened to every sheet).

![Problems fixed](images/cleaning_issues.png)

### My three rules

1. **Never change anything silently.** Every fix is counted in the log, and fixed cells carry a `fix_note` in the final table.
2. **Raw files stay untouched.** The script reads `data/raw` and writes to `data/clean`.
3. **Use the sheet's own totals as an answer key.** Each month reports Total Income, Total Cost of Sales and Total Expenses. If the lines I read do not add up to those, something is wrong and the size of the gap tells me what.

### The steps

| Step | What I did | Count |
|---|---|---|
| **Read every sheet** | Looped over all sheets of all three workbooks, worked out the month from the sheet name (`Jan-24`, `Sept`, `2025-03`...), and found the header row by searching for "Account" / "Line Item" | 37 sheets |
| **Dealt with odd sheets** | Dropped the identical duplicate October 2024 sheet. Flagged the empty July 2023 sheet as a missing month | 1 and 1 |
| **Fixed the units** | Found "UGX '000" in the 2023 sheets and multiplied by 1,000 | 11 sheets |
| **Standardised account names** | Mapped every spelling to 15 standard accounts | 206 renamed |
| **Text to numbers** | Stripped `UGX` and commas, converted to numbers | 55 |
| **Costs positive** | Took absolute values of costs; the account's section says it is a cost | 114 negatives |
| **Separated totals and notes** | Rows called Total..., Net Profit or Gross Profit are kept apart as the answer key; notes ignored | 4 notes |
| **Reconciled every month** | Compared my line sum with the sheet totals (below) | 10 fixes |
| **Filled gaps** | An account row left out because nothing was paid became 0 (the totals agreed) | 35 |
| **Estimated July 2023** | See below | 15 lines, flagged |
| **Un-pivoted the budgets** | Months across the page became one row per month and account; years read from each sheet's title, not its position | 540 rows |
| **Checked the budget totals** | 2024 Marketing's "Total" was 5,000 higher than its months added up to. I used the months | 1 |

### The reconciliation, with two real examples

For each month and each section I calculated `difference = total reported on the sheet − sum of the lines I read`.

- **Difference is zero:** nothing to do.
- **One blank cell and a positive difference:** the blank is the missing number. *Example: Utilities in March 2024 was blank. The expense total was 7,985 higher than the other lines, so Utilities = 7,985.* That fixed 6 blanks.
- **A negative difference and one line that would be about a tenth of its written value:** an extra zero was typed. *Example: Transport in March 2025 was written as 222,010. The costs were 199,809 too high, and 222,010 − 199,809 = 22,201, which is a normal month of transport.* That fixed 4 typos.
- **Anything else:** would go back to the owner. None were left.

After the fixes, **all 35 real months add up exactly to their own sheet totals** (the script stops if they do not).

### The missing month

July 2023 has no data. I could not leave a hole in a time series I am about to forecast, and I did not want to invent numbers quietly. My method, and the flag:

> each account for July 2023 = the same account in July 2024 × (that account's 2023 total over its 2024 total for the other eleven months)

This keeps the seasonal pattern and quarterly payments (insurance was paid in July). The 15 rows carry `is_estimated = True`, and the dashboard marks the point. The estimate for revenue is 320,475. In real life I would ask the owner for the figure. Because I generated this data, I can check my own estimate against the truth: it was about 3.7% low. The effect on the forecast is small, since it is one month of 36.

### Other checks

- 540 rows, no blanks, every month has exactly 15 accounts.
- Budget totals recomputed from months.
- I compared my cleaned figures with the true figures the generator knows. Budgets matched exactly, and real months matched except for rounding in the thousands-based 2023 sheets (at most 50 units on a line).

### Judgement calls I would explain in an interview

- **Totals as an answer key** let me repair blanks and typos with evidence rather than guessing.
- **Not trusting the budget "Total" column** when it disagreed with its months.
- **Blank ≠ missing.** Insurance and professional fees are paid quarterly, so a blank in a non-payment month is a true zero. The reconciliation tells the difference.
- **Flagging the estimate** instead of blending it in.

### The same in Excel

| Task | Excel |
|---|---|
| Check a month adds up | `=SUM(B6:B9)-B10` next to each total |
| Blank → missing amount | `=B20-SUM(B12:B19)` (total minus the other lines) |
| Spot an extra zero | `=B12/AVERAGE(otherMonths)` and look for 10 |
| Thousands to units | multiply the column by 1000 (Paste Special > Multiply) |
| Text to numbers | `=VALUE(SUBSTITUTE(SUBSTITUTE(A2,"UGX",""),",",""))` |
| Standardise names | a mapping table + `=VLOOKUP(A2, map, 2, FALSE)` |
| Combine 36 sheets | Power Query > From Folder (or copy each month into one table) |
| Months across → down | Power Query > Unpivot Columns |

---

## 5. Step 3: Budget vs actual in Excel

Workbook: `excel/budget_vs_actual_and_forecast.xlsx`. Every number except the raw inputs is a **live formula** (665 formulas, no errors). Blue text is typed-in input, black is a formula, green is pulled from another sheet, yellow is an assumption you can change.

| Sheet | What it does |
|---|---|
| `About` | key results, linked to the other sheets |
| `Data_2025` | the cleaned 2025 budget and actual for each cost line and month (inputs) |
| `Budget_vs_Actual` | `SUMIFS` to total each line, then variance, variance %, share of the overspend, and an Over/Under/On budget flag (threshold ±1%, in a yellow cell) with a bar chart |
| `Monthly_Variance` | variance for each line and month with a running total |
| `Backtest`, `Forecast_Model` | the forecast (next section) |

Key formulas: `=SUMIFS(Data_2025!$E:$E, Data_2025!$B:$B, $A5)` (actual for a line), `=C5-B5` (variance), `=IF(B5=0,0,D5/B5)` (variance %), `=D5/$D$16` (share of net overspend).

### 2025 operating costs vs budget

| Cost line | Budget | Actual | Variance | % | Share of overspend |
|---|---|---|---|---|---|
| Transport | 250,000 | 265,499 | +15,499 | **+6.2%** | 54% |
| Marketing | 160,000 | 167,200 | +7,200 | **+4.5%** | 25% |
| Utilities | 96,000 | 97,345 | +1,345 | +1.4% | 5% |
| Office supplies | 36,000 | 36,433 | +433 | +1.2% | 2% |
| Salaries & wages | 620,000 | 627,006 | +7,006 | +1.1% | 24% |
| Bank charges | 30,000 | 30,299 | +299 | +1.0% | 1% |
| Insurance, Rent, Licences | 308,000 | 308,000 | 0 | 0.0% | 0% |
| Professional fees | 40,000 | 38,800 | −1,200 | −3.0% | −4% |
| Repairs & maintenance | 60,000 | 58,201 | −1,799 | −3.0% | −6% |
| **Total** | **1,600,000** | **1,628,783** | **+28,783** | **+1.8%** | 100% |

(The shares add to 100% because the under-spends on professional fees and repairs offset part of the overspends.)

### Is it a habit?

I ran the same comparison for 2023 and 2024:

| Cost line | 2023 | 2024 | 2025 |
|---|---|---|---|
| Transport | −0.4% | −3.6% | **+6.2%** |
| Marketing | −0.7% | +2.9% | **+4.5%** |
| Utilities | +1.0% | −0.3% | +1.4% |
| Salaries & wages | +2.0% | −0.4% | +1.1% |
| Total operating costs | +0.5% | −0.5% | **+1.8%** |

Transport was *under* budget in 2023 and 2024. The overspend is **new in 2025**, and it is not one bad month: transport was over budget in **10 of 12 months**. Marketing's overspend is lumpier: October (+3.6k), May (+2.4k) and November (+1.5k) do most of the damage.

### Revenue and profit against plan

| | Budget | Actual | |
|---|---|---|---|
| Revenue | 4,700,000 | 4,800,000 | **+2.1%** |
| Cost of sales | 2,538,000 | 2,614,275 | **+3.0%** |
| Gross margin | 46.0% | 45.5% | −0.5 points |
| Operating costs | 1,600,000 | 1,628,783 | +1.8% |
| Operating profit | 562,000 | 556,917 | **−0.9%** |

Revenue beat budget by 100,000, but cost of sales grew faster than sales (54.5% of revenue against 54.0% planned). That half-point margin slip is worth about **22,000**, nearly as much as the entire operating-cost overspend. It is easy to miss if you only look at the overhead lines.

---

## 6. Step 4: Forecast revenue, January to June 2026

Script: `python/03_variance_and_forecast.py`. The same method is in the Excel workbook (`Backtest` and `Forecast_Model` sheets) so you can see every step.

### The method: straight-line trend × seasonal index

Revenue has two obvious features: it grows over time, and it has a yearly shape (soft January and February, strong November and December). I model both:

1. **Trend.** Fit a straight line through the 36 monthly revenues (`SLOPE` and `INTERCEPT` in Excel). The line gives the "normal" revenue for any month.
2. **Seasonal index.** For each month, divide actual revenue by the trend value. Average those ratios for each calendar month (three Januaries, three Februaries...), then rescale so the twelve indexes average 1.
3. **Forecast = trend value × seasonal index** for that calendar month.

| Month | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Index | 0.949 | 0.928 | 0.960 | 0.985 | 0.994 | 0.996 | 0.945 | 1.000 | 1.003 | 1.035 | 1.080 | 1.124 |

So February runs about 7% below trend and December about 12% above it.

### Testing it: the backtest

A forecast means little until it has been tested on months it has not seen. I pretended it was the end of June 2025, fitted everything on the first 30 months, forecast July to December 2025, and compared with what really happened. I tried four methods:

![Backtest](images/backtest_comparison.png)

| Method | Average error (MAPE) | Bias |
|---|---|---|
| 1. Repeat June every month | 6.3% | −4.3% |
| 2. Same month last year | 9.5% | −9.5% (ignores growth) |
| 3. Straight-line trend only | 5.3% | −3.7% (ignores seasonality) |
| **4. Trend × seasonal index** | **1.6%** | **−0.6%** |

| Month | Actual | Forecast (method 4) | Error |
|---|---|---|---|
| Jul 2025 | 380,688 | 376,542 | −1.1% |
| Aug | 401,571 | 403,730 | +0.5% |
| Sep | 410,906 | 405,856 | −1.2% |
| Oct | 423,295 | 424,089 | +0.2% |
| Nov | 458,952 | 439,199 | −4.3% |
| Dec | 461,136 | 470,480 | +2.0% |

The method needs both parts: trend alone and seasonality alone are each three to six times worse. (MAPE = the average of |forecast − actual| ÷ actual.)

### The forecast

I refitted on all 36 months (slope about 3,183 per month):

| Month | Forecast | 80% range | Same month 2025 | Change |
|---|---|---|---|---|
| Jan 2026 | 404,502 | 393,360 – 415,644 | 363,007 | +11.4% |
| Feb | 398,696 | 387,714 – 409,678 | 358,335 | +11.3% |
| Mar | 415,565 | 404,118 – 427,011 | 357,989 | +16.1% |
| Apr | 429,474 | 417,644 – 441,304 | 383,200 | +12.1% |
| May | 436,464 | 424,442 – 448,486 | 398,391 | +9.6% |
| Jun | 440,577 | 428,442 – 452,713 | 402,528 | +9.5% |
| **Total** | **2,525,278** | **about 2.46M – 2.59M** | 2,263,450 | **+11.6%** |

December 2025 was 461,136, so January 2026 drops to about 405k and February is the low point at about 399k, then revenue recovers from March.

**The range.** The backtest errors had a spread (standard deviation) of 2.2%. I used ±1.28 × that around each month, which should cover roughly 80% of outcomes. With only six test months it is a rough guide, not a guarantee.

**A caution about the trend line.** Because the strong months (Nov, Dec) always fall at the end of a year, the fitted straight line comes out a little steeper than the real underlying growth, and the seasonal indexes compensate. So do not quote the slope alone as "growth per month". Only the trend and seasonal index together give a sensible forecast.

### Doing the same in Excel

1. Number the months `t = 0, 1, 2, ...` in column A, revenue in column D.
2. `=SLOPE(D8:D43, A8:A43)` and `=INTERCEPT(D8:D43, A8:A43)`.
3. Trend: `=$intercept + $slope * A8`. Ratio: `=D8/E8`.
4. Seasonal index for month m: `=AVERAGEIF(calendarMonthColumn, m, ratioColumn)`, then divide each by the average of the 12.
5. Forecast: `=trend * INDEX(indexRange, month)`.
6. Backtest: do the same on the first 30 rows only and compare with the last 6.

---

## 7. Step 5: Visualise in Tableau

Full steps, calculated fields and publishing instructions: **[tableau/TABLEAU_GUIDE.md](tableau/TABLEAU_GUIDE.md)**.

In short: export the final tables (`data/output/tableau_finance_data.xlsx`), connect Tableau Public to that workbook, build five worksheets (KPI tiles, revenue with forecast and range, costs vs budget by line, running overspend, optional variance heat map), place them on a fixed 1200 × 800 dashboard, then **File > Save to Tableau Public** and paste the link into this README and the portfolio site.

Design choices: red appears only where money was overspent; blue is actual; brass is the forecast; grey is context. Every chart title states the finding ("Costs finished 1.8% over budget; transport leads") instead of naming the chart.

---

## 8. Insights and recommendations

1. **Look hard at transport.** It is 54% of the net overspend, it was over budget in 10 of 12 months, and it was under budget in the two previous years, so something changed in 2025. I would check fuel prices and delivery volumes first. One thing worth testing: wholesale grew from 31% of revenue (2023) to 35% (2025), and wholesale orders are probably delivered. That is a hypothesis to check against delivery records, not something this data proves.
2. **Put a cap and an approval step on marketing.** It finished 4.5% over, with three heavy months (May, October, November). Tie each month's spend to a named campaign.
3. **Watch the margin, not only the overheads.** Revenue beat budget, yet operating profit missed plan by 0.9% because cost of sales rose to 54.5% of revenue (budget 54.0%). That half point is worth about 22,000 a year. Check supplier prices and discounts given.
4. **Do not read the small under-spends as savings.** Repairs and professional fees came in 3% under. If maintenance was postponed, it comes back later.
5. **Plan for about 2.5M of revenue in January to June 2026**, with the weakest months in January and February (about 400k each). Plan cash around the low end of the range (2.46M) and add stock for the March recovery.
6. **Build the 2026 budget from the forecast, not from last year's budget.** Transport and marketing budgets need to grow with volume, and the 2025 overspend suggests the old budgets were too low.
7. **Fix the monthly accounts template.** One layout, one unit, one list of account names, totals as formulas, and no blank cells (use 0). This project needed 206 account renames, 6 gap repairs and 4 typo corrections, and one month was never filled in.

## 9. Limits, and what I would do next

- **Synthetic data.** Real accounts have stock write-offs, tax, depreciation and one-off items that I did not model.
- **One estimated month.** July 2023 was estimated from the next year; I flag it everywhere, but it is not real data.
- **Revenue only.** I forecast revenue, not costs or profit. A natural next step is to forecast cost of sales as a percentage of revenue and the overheads against the new budget.
- **Straight-line trend.** Growth will not stay linear forever. Three years gives only three seasonal cycles, so the indexes will shift as more data comes in.
- **A short test.** The backtest covers six months, so the 1.6% error and the 80% range are rough.
- **No price/volume split.** I cannot say how much of the transport overspend is higher fuel prices and how much is more trips.
- **Next:** forecast each revenue stream separately, add a cash-flow view, and test Holt-Winters (a method that updates trend and seasonality as it goes) against this one.

## 10. Run it yourself

```bash
pip install -r requirements.txt

python python/01_generate_data.py          # creates the messy Excel files in data/raw
python python/02_clean_data.py             # reads, reconciles and combines them
python python/03_variance_and_forecast.py  # budget vs actual, backtest, forecast
python python/04_build_excel_workbook.py   # builds excel/budget_vs_actual_and_forecast.xlsx
python python/05_charts_and_exports.py     # images and the Tableau workbook
```

The random seed is fixed, so you get the same numbers quoted here. After building the Excel workbook, open it once in Excel so that the formula results are calculated and saved (the version in this repo is already calculated).

---

<div align="center"><sub>Rodney J. Mulondo · RJ Analytics · Kampala, Uganda · Synthetic data for portfolio purposes</sub></div>
