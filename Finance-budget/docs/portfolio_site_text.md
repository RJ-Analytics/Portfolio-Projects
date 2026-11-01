# Wording check for the portfolio site (index.html, project 2)

Your site card already matches this project. Three small things to know:

1. **Forecast figure.** The card says "about 2.5M". The model gives **2.53M** for January to June 2026, so "about 2.5M" is fine.
2. **Three years of data.** The model uses 36 months (2023 to 2025); one month (July 2023) was missing from the source and is estimated. Optional addition to the card: "one missing month estimated and flagged".
3. **Backtest.** You can now quote it: "tested on the last six months of 2025 with a 1.6% average error".

Suggested card text (replaces the paragraph under the heading):

> Combined three years of monthly accounts from 36 sheets, reconciled each month to its own totals, and compared 2025 spending with budget in Excel. Costs finished 1.8% over budget, with transport and marketing behind 79% of the overspend. A trend-plus-seasonality forecast, tested on the last six months of 2025 (1.6% average error), points to about 2.5M in revenue for January to June 2026.

**What I did:** Cleaned and combined the monthly records with pandas in Python (three workbooks, one sheet per month, mixed layouts and units), checking every month against its own reported totals. Calculated budget vs actual for each cost line in Excel with live formulas. Forecast revenue with a linear trend plus a seasonal adjustment, and checked it against the last six months of known data. The charts are in Tableau.

**What I found:** Total costs ran 1.8% over budget. Transport (+6.2%) and marketing (+4.5%) were the largest overspends, and transport was over budget in 10 of 12 months. Revenue beat budget by 2.1%, but cost of sales grew faster than sales, so operating profit still finished 0.9% below plan. The forecast shows revenue easing in January and February, then recovering from March.
