# Text for the portfolio site card (Project 3: Inventory)

**Title:** Inventory & Reorder Analysis

**Short description (card):**
Analysed a year of stock movements for a 300-product grocery shop to find what is about to run out and where cash is stuck on the shelf. 27 products (9%) sit below a 14-day minimum, 17 of them dairy (9 days of cover overall), while drinks and grains hold 57-58 days and about UGX 77M of excess.

**Tools:** Excel · MySQL · Python (pandas) · Tableau Public

**What I did:**
- Cleaned 116,426 messy movement rows (4 date formats, duplicate exports, wrong units, 5 kinds of bad product code) with a counted cleaning log
- Modelled products, suppliers and a stock-movement ledger in MySQL; wrote 12 analysis queries
- Calculated days of cover, safety stock, reorder points, ABC classes, turnover and shrinkage
- Built an Excel workbook with live formulas and a Tableau dashboard

**Key finding:** Fixing every low-stock item costs about UGX 90.8M, less than the UGX 103.5M tied up in overstock, so the shop can reorder by pausing Drinks and Grains buying.

**Links:** GitHub repo · Tableau Public dashboard (add link once published)

**Note:** The GitHub README lists a different set of tools for this project; update it to match the line above.
