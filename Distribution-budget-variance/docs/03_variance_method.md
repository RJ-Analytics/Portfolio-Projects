# Variance method

**Variance = actual - budget.** For a cost, positive means more was spent than planned. "Profit impact" flips the sign for costs so a positive
number is always good for profit.

The unit of analysis is **budget line x depot x month**. Every line has a behaviour in `data/raw/budget_lines.csv`:

| Behaviour | Example | How it is split |
|---|---|---|
| Variable | Fuel (driver: litres), casual labour (cases), commissions (net sales) | Volume + price |
| Fixed | Salaries, rent, depreciation | All price / rate |
| Lump sum, Phased | Annual fleet insurance, audit fee, licences, promotion campaigns | Timing + price |

## Volume and price (variable lines)
```
budget rate  = budget amount / budget quantity
volume effect = (actual quantity - budget quantity) x budget rate
price effect  = actual variance - volume effect   ( = (actual rate - budget rate) x actual quantity )
```
*Fuel, September 2025 (one depot):* if the depot used 5% more litres than budgeted, volume captures that 5% at the **budgeted** price per litre; the rest
is the pump price being higher than planned. "Price / rate" also absorbs efficiency and one-offs, because the data does not separate them: say so when
presenting.

## Timing (lump-sum and phased lines)
Timing means money moved between months but the year is unchanged.
```
full-year variance of the line (this depot, this year) = FYV ;  full-year budget = FYB
timing effect in month m = variance in month m - FYV x (budget in month m / FYB)
price effect             = the remainder (FYV spread on budget phasing)
```
Timing therefore nets to **zero over the year** by construction; the script asserts it.
*Fleet insurance FY2025:* budget UGX 16.0m in November. Actual UGX 16.4m paid in August. FYV = +0.4m. August: variance +16.4m, timing +16.4m. November:
variance -16.0m, timing -16.4m, price +0.4m (the premium was 2.5% higher). Q3 looks 16.4m worse and Q4 16.4m better; the year is +0.4m.

## From lines to the P&L bridge
The same volume/price split is applied to revenue (cases x net price per case by category) and cost of sales (cases x unit cost; freight on cases;
shrinkage on sales), giving the operating-profit bridge in `reports/tables/operating_profit_bridge.csv`. Revenue and cost-of-sales effects use
category-level cases, so mix between categories shows up inside volume.

## Exceptions
A budget line is an exception in a month when **|variance| >= UGX 1.0m and |variance| >= 10% of budget** (thresholds in `config.py`, `Assumptions` in
Excel). The unit is line x month (all depots); the depot drill-down is in the dashboard. Thresholds were chosen by trying a grid: UGX 1m / 10% gives about
1.4 flags a month and covers two-thirds of gross absolute variance; loosening to 0.5m / 10% gives 30 flags (about 2.5 a month) and 76% coverage.

## Rolling forecast
At cut-off month c, for each line (all depots together):
* Timing lines: full-year forecast = MAX(full-year budget, YTD actual). The idea: if the insurance is already paid, the Q4 budget for it disappears.
* Other lines: YTD actual + remaining budget x (actual / budget over the last three months).
* Static comparison: YTD actual + remaining budget.

It is deliberately simple: a rule a finance team can run in Excel and explain to a board.

## Limits
Monthly granularity hides within-month swings. Rates are derived from ledger amounts and driver logs, not from invoices. Price absorbs everything that
is not volume or timing. The decomposition of revenue ignores mix within a category. All data is simulated, so effect sizes are illustrative.
