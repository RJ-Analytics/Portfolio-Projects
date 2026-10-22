# Interpreting the results (and what to say plainly)

## The finding
About **0.31** of a depreciation reaches consumer prices within a year (95% interval 0.08 to 0.54). The effect is concentrated at **two to three quarters**
after the move: roughly 61% has arrived by +2 quarters and 94% by +3. Lag coefficients: -0.02, 0.06, 0.15, 0.10, 0.02.

| Depreciation | Price level after a year (central) | Range (95%) |
|---|---|---|
| 5% | +1.5 pp | +0.4 to +2.7 |
| 10% | +3.1 pp | +0.8 to +5.4 |
| 20% | +6.2 pp | +1.6 to +10.7 |

A 10% depreciation therefore adds about as much as 2.3 quarters of normal inflation (1.3% a quarter).

## Why timing matters for policy
Prices barely move in the quarter of the shock (the same-quarter effect is indistinguishable from zero) and the biggest effect lands two quarters later. A
policymaker who waits for inflation to appear will be reacting to a shock that has largely already happened; the case for acting early rests on the peak
lag, not on the size.

## What to be careful about
1. **Controls matter.** Without oil, foreign inflation and the output gap the estimate is about -0.1 and not significant. Present the controlled estimate
   and be ready to explain why (global inflation and a stronger shilling coincided in 2021-22).
2. **The interval is wide.** Report the range. A policy decision should not hinge on 0.31 versus 0.25.
3. **One year matters.** Leaving out 2024 drops the estimate to 0.15; the peak at lag 2 survives every exclusion.
4. **Headline vs core.** Core CPI shows 0.21 and a flatter profile; headline includes food and energy that respond more.
5. **Simulated data.** The conclusion is about the method; do not quote 0.31 as Uganda's pass-through.

## Using the workbook (`excel/passthrough_workbook.xlsx`)
Open the **Sensitivity** sheet. Yellow cells: size of the depreciation, model specification (dropdown of the 14), price index and the grid of
pass-through assumptions in table B. Read: extra inflation by quarter, cumulative price effect with low/high range, the price index with and without the
shock, quarters until half the effect has arrived (2) and the biggest quarter (2). The Checks sheet should read OK. After a change in B3 or B4 the
"baseline" check is designed to flag CHECK: it only holds for the shipped inputs.
