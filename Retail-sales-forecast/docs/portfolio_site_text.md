# Suggested wording for the portfolio site (index.html, project 1)

The numbers on the site already match this project (8,400 orders, about 60% from two categories, December peak).
The project also uses two years of history so it can forecast. If you want the site to say so, these are the changes:

**Kicker:** Sales & marketing · Retail store, two years of sales (2024–2025)

**Card paragraph:** Cleaned a messy export of 8,400 sales orders for 2025 (plus 7,490 from 2024), modelled it in MySQL, and built a dashboard of sales by month and category. Groceries and household goods make up about 62% of sales, and sales climb sharply in November and December. A simple seasonal forecast, tested on the last six months of 2025 with a 3.3% average error, points to about 591k in sales for January to June 2026.

**What I did:** Explored the export in Excel, then scripted the cleaning in Python (pandas) so every fix is counted and repeatable. Loaded the clean tables into MySQL with primary and foreign keys and used GROUP BY, joins and window functions to total sales by month, category and product. Forecast six months ahead by applying last year's pattern and growth, and checked it against four simpler methods. Built the dashboard in Tableau.

**What I found:** Groceries and household goods bring in about 62% of sales. November and December make up 24% of the year's sales, so stock and promotions need planning from October. Friday and Saturday sell about 54% more per day than other days. Sales should keep growing in the first half of 2026, but about 1 point slower than last year's growth if the recent trend holds.

**Tools:** Excel, MySQL, Python, Tableau (add the Python icon to the tool chips)
