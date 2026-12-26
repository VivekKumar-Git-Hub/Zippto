# Zippto Night Owl — Data Dictionary & Source-to-Database Mapping

Authoritative dataset: `zippto_night_owl_v1.1.zip` (all 9 files preserved unmodified in `data/raw/extracted/`).

## 1. Source Files Overview

| File | Rows | Cols | Primary Key | Purpose |
|---|---:|---:|---|---|
| `orders.csv` | 340,249 | 15 | `order_id` (after dedup) | Raw order events (16 weeks: 3 Aug – 22 Nov 2026 IST; includes refunds `-R`, cancellations, duplicates, test orders) |
| `customers.csv` | 42,000 | 3 | `customer_id` | Customer dimension (home city, signup date) |
| `stores.csv` | 28 | 3 | `store_id` | Store dimension (7 per city; 16 `night_enabled=True`, 12 `False`) |
| `riders.csv` | 240 | 2 | `rider_id` | Rider dimension (60 per city) |
| `experiment_assignment.csv` | 42,000 | 3 | `customer_id` | Free-delivery A/B assignment (`free_delivery`: 21,098; `control`: 20,902; all assigned `2026-09-28`) |
| `cost_rider_by_hour.csv` | 24 | 2 | `hour` | Hourly rider payout per order (00–03: ₹58; 04–05 & 22–23: ₹42; 06–21: ₹34) |
| `cost_sheet.json` | 4 keys | — | — | `gross_margin_on_goods=0.22`, `packaging_cost_per_order=7.0`, `night_store_cost_per_store_per_night_inr=2300.0` |
| `README.md` | — | — | — | Dataset documentation |
| `questions.md` | — | — | — | Official definitions and 12 business questions |

## 2. `orders.csv` Column Dictionary

| Column | Raw Type | Key | Nulls | Description & Quality Observations |
|---|---|---|---:|---|
| `order_id` | string | PK (post-dedup) | 0 | Order ID (`O0000001`). Refunds carry `-R` suffix (`O0020136-R`). 3,702 duplicate `order_id` rows removed. |
| `customer_id` | string | FK → `customers` | 0 | 917 raw rows use `C_TEST_QA` (100% overlap with `is_test=True`). All other IDs match `customers.csv` & `experiment_assignment.csv`. |
| `store_id` | string | FK → `stores` | 0 | 28 valid stores. Night orders occur exclusively at the 16 `night_enabled=True` stores. |
| `rider_id` | string | FK → `riders` | 0 | 240 valid riders. 0 missing FKs. |
| `city` | string | — | 0 | 13 spelling variants across 102,359 non-canonical rows (`BLR`, `Bangalore`, `bengaluru `, `Bombay`, `mumbai`, `Gurgaon`, `gurugram`, `Hyd`, `hyderabad `). Normalized to 4 cities; 0 mismatches vs `stores.city`. |
| `created_at` | string | — | 0 | Mixed timezone! `app` (238,025 rows) in IST `YYYY-MM-DD HH:MM:SS`; `legacy_pos` (102,224 rows) in UTC `YYYY-MM-DDTHH:MM:SSZ`. Converted to `created_at_ist` while keeping raw column. |
| `source_system` | string | — | 0 | `'app'` (238,025) or `'legacy_pos'` (102,224). Exact 1:1 match with UTC `'Z'` suffix. |
| `status` | string | — | 0 | `'DELIVERED'` (321,328 raw), `'REFUNDED'` (10,128 raw), `'CANCELLED'` (8,793 raw). |
| `gmv` | float | — | 0 | Gross merchandise value (INR). Negative for `REFUNDED` rows (`-3166.67` to `4088.40`). |
| `discount` | float | — | 0 | Promo discount (INR, 0 to 75). Applied only when `promo_code` is `SAVE15` or `NIGHT15`. |
| `delivery_fee` | float | — | 0 | Day: ₹15.00; Night Control: ₹25.00; Night Free Delivery: ₹0.00. |
| `promo_code` | string | — | 280,899 | `NaN` (no promo → normalized to `'NONE'`), `'SAVE15'` (day only), `'NIGHT15'` (night only). |
| `promised_minutes` | int | — | 0 | **10** min during day (04–24 IST), **15** min during night (00–04 IST). |
| `delivered_minutes` | float | — | 18,921 | Null for `CANCELLED` & `REFUNDED` rows (exact 18,921). Floored at `4.0` min (`9.05%` of delivered orders). |
| `is_test` | bool | — | 0 | `True` for 917 QA rows (100% identical to `customer_id == 'C_TEST_QA'`). |

## 3. Source-to-Database Mapping (PostgreSQL / SQLite)

| Source File | Raw Schema Table | Cleaned Analytical Table | Key Transformations |
|---|---|---|---|
| `orders.csv` | `raw.orders` | `analytics.clean_orders_delivered` | UTC→IST, city normalization, dedup on `order_id`, exclude `is_test`, separate `CANCELLED`/`REFUNDED`, join refund amount & costs |
| `orders.csv` (`status='REFUNDED'`) | `raw.orders` | `analytics.clean_orders_refunds` | Preserved for audit; linked via `orig_order_id = TRIM('-R')` |
| `orders.csv` (`status='CANCELLED'`) | `raw.orders` | `analytics.clean_orders_cancelled` | Preserved for audit; excluded from delivered KPIs |
| `stores.csv` × post-launch dates | — | `analytics.clean_store_nights` | Complete Cartesian grid: 16 night-enabled stores × 56 nights = 896 rows (incl. zero-order nights) |
| `stores.csv` | — | `analytics.dim_stores` | 1:1 copy |
| `riders.csv` | — | `analytics.dim_riders` | 1:1 copy |
| `customers.csv` | — | `analytics.dim_customers` | 1:1 copy |
| `experiment_assignment.csv` | — | `analytics.dim_experiment_assignment` | 1:1 copy |
| `cost_rider_by_hour.csv` | — | `analytics.dim_rider_cost_by_hour` | 1:1 copy |

## 4. Ambiguities & Analytical Observations
1. **Refunds & gross margin:** `cost_sheet.json` defines `Net revenue = 22% * (GMV - discount) + delivery fee`. Because refunds aren't explicitly subtracted inside that sentence, we report `v1` (exact formula) as primary plus `v2` (`22%*(GMV - refund - discount)`) and `v3` (`net rev - full refund`) as sensitivity checks. All three show negative overall night CM.
2. **Delivered minutes floor:** 9.88% of day orders and 1.22% of night orders sit exactly at `4.0` minutes, indicating synthetic lower-bound clipping.
3. **Zero-order store-nights:** Every single one of the 896 possible post-launch store-nights had ≥10 orders (min 10, median 31, max 66), so `zero_order_store_nights = 0`; the schema and SQL still explicitly handle zero-order store-nights via `clean_store_nights`.
