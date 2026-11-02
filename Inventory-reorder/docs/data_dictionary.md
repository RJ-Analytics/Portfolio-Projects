# Data dictionary

All money in UGX. All dates 2025 unless stated. Synthetic data.

## data/clean/products_clean.csv (300 rows)
| Column | Meaning |
|---|---|
| product_code | Unique code, e.g. DAI-001 (3-letter category + number) |
| product_name | Product name with size |
| category | One of 10 categories |
| supplier_id | Link to suppliers_clean |
| pack_size | Units per carton |
| unit_cost | Cost per unit |
| unit_price | Selling price per unit |
| shelf_life_days | Days before expiry |

## data/clean/suppliers_clean.csv (12 rows)
supplier_id, supplier_name, city, lead_time_days (order → delivery), payment_terms_days, delivery_days (weekdays delivering).

## data/clean/stock_movements_clean.csv (114,696 rows)
| Column | Meaning |
|---|---|
| movement_id | Unique ID |
| movement_date | ISO date |
| product_code | Product |
| movement_type | Opening, Receipt, Sale, Adjustment |
| qty_units | **Signed units**: receipts/opening positive, sales negative, adjustments either |
| unit_cost | Cost per unit on that movement |
| reference | Source document (GRN, POS batch, etc.) |
| reason | For adjustments: Expiry, Damage, Missing, Count correction, Unspecified |

`unmatched_movements.csv` holds the 10 "Misc item" rows that match no product.

## data/output/stock_position.csv (300 rows, one per product)
| Column | Meaning |
|---|---|
| current_stock | Units on hand at 31 Dec 2025 (sum of ledger) |
| units_sold_90d, avg_daily_sales, std_daily_sales | Sales 3 Oct - 31 Dec 2025 |
| days_of_cover | current_stock ÷ avg_daily_sales |
| status | Below minimum (< 14 days), OK, Overstocked (> 35), No recent sales |
| safety_stock | ceil(1.65 × std × √lead_time) |
| reorder_point | ceil(avg × lead_time + safety_stock) |
| below_reorder_point | current_stock ≤ reorder_point |
| stockout_before_delivery | days_of_cover < lead_time_days |
| projected_stockout_date | 31 Dec 2025 + days_of_cover |
| stock_value | current_stock × unit_cost |
| units_sold_2025, sales_value_2025 | Full-year sales (value at price) |
| cumulative_share_pct, abc_class | ABC by sales value: A ≤ 80%, B ≤ 95%, C rest |
| suggested_order_units / _cost | Units to reach 21 days of cover (capped at 80% shelf life) and their cost |
| excess_units / excess_value | Units above 35 days of cover, and their cost |

## Other outputs
- `kpis.csv`: headline numbers used in the README
- `category_cover.csv`, `supplier_summary.csv`, `abc_summary.csv`: summaries
- `below_minimum_products.csv`, `overstock_products.csv`: filtered lists
- `monthly_stock.csv`: month-end stock value, units received/sold, COGS
- `shrinkage_by_category_reason.csv`, `shrinkage_rate_by_category.csv`: write-offs
- `minimum_days_sensitivity.csv`: products below minimum if the rule were 7/10/14/21/28 days
- `docs/cleaning_log.csv`: every cleaning step with row counts
