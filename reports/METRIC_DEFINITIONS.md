# Centralized Metric Definitions — Zippto Night Owl

Every page, API endpoint, SQL query, and report references these authoritative definitions.

| Metric | Formula | Numerator / Denominator | Population & Window | Notes / Source |
|---|---|---|---|---|
| **Delivered Orders** | `COUNT(*)` | Eligible delivered rows | Cleaned, deduped, non-test, `status='DELIVERED'` (16w: `316,981`; W9–16: `173,726`) | Excludes `CANCELLED`, `REFUNDED` (`-R`), duplicates, `is_test=True`. |
| **Gross GMV** | `SUM(gmv)` | Sum of delivered order GMV | Filtered delivered orders | In INR (₹). |
| **Net GMV** | `SUM(gmv - refund_amount)` | Gross GMV minus linked `-R` refund amounts | Filtered delivered orders | 100% of refunds linked to parent order; 0 orphans. |
| **Gross AOV** | `SUM(gmv) / COUNT(*)` | Gross GMV / Delivered Orders | Filtered delivered orders | Explicitly labeled **Gross AOV** (`Night: ₹475.08`, `Day: ₹575.30`). |
| **Night Order Classification** | `00:00:00 <= created_at_ist < 04:00:00` | Binary flag `is_night` | After UTC→IST (`+05:30`) conversion | `Day` = all other IST hours (`04:00–23:59:59`). |
| **Since Launch** | `created_at_ist >= '2026-09-28 00:00:00'` | Binary flag `since_launch` | Weeks 9–16 (56 nights, 28 Sep – 22 Nov 2026 IST) | Evaluated *after* IST conversion. |
| **Night Order Share (%)** | `SUM(is_night) / COUNT(*) × 100` | Night orders / All orders | Post-launch delivered (`16.89%`) | Reflects active filter context. |
| **Overall Repeat Customer Rate (%)** | `COUNT(buyers ≥2 orders) / COUNT(buyers ≥1 order) × 100` | Repeat buyers / Unique buyers | Filtered delivered (`84.40%` post-launch all) | **Distinct** from Night Repeat Rate! |
| **Night Repeat Customer Rate (%)** | `COUNT(night buyers ≥2) / COUNT(night buyers ≥1) × 100` | Repeat night buyers / Unique night buyers | Post-launch night delivered (`85.72%`, Q8) | Official answer to Q8. |
| **On-Time Delivery (%)** | `AVG(delivered_minutes <= promised_minutes) × 100` | On-time orders / Delivered orders | Uses per-order `promised_minutes` (`15m` night, `10m` day) | Inclusive `<=` check. Strict `<` is reported for sensitivity. |
| **SLA Breach (%)** | `100 - On-Time Delivery (%)` | Late orders / Delivered orders | Same as On-Time | Night: `19.69%`; Day: `33.42%`. |
| **Refund Rate (GMV %)** | `SUM(refund_amount) / SUM(gmv) × 100` | Refunded GMV / Gross GMV | Parent delivered order window | Count-based rate also reported separately (`4.62%` night vs `2.99%` day). |
| **Net Revenue (per order)** | `0.22 × (gmv - discount) + delivery_fee` | Per `cost_sheet.json` | Delivered orders | Exact Zippto revenue formula. |
| **CM Before Fixed Store Cost** | `Net Revenue - rider_cost - packaging(₹7)` | Variable margin per order | Delivered orders | Night: `+₹48.71` blended, `+₹61.99` Control. |
| **Night Store Cost Allocation** | `₹2,300 / active_orders_in_store_night` | Fixed cost per night-enabled store-night | 16 night-enabled stores × 56 nights = `896` store-nights (`₹20,60,800`) | Zero-order store-nights are NOT divided by zero; retained in `clean_store_nights` & aggregate CM. |
| **Contribution Margin (Primary v1)** | `Net Revenue - rider_cost - ₹7 - night_store_cost_alloc` | Full margin per order | Exact `cost_sheet.json` | Night: `-₹21.52/ord`; Day: `+₹97.17/ord`. |
| **CM Sensitivity v2** | `0.22 × (gmv - refund - discount) + delivery_fee - costs` | Refunds lower 22% margin base | Sensitivity | Night: `-₹24.36/ord`; Day: `+₹94.88/ord`. |
| **CM Sensitivity v3** | `CM_v1 - refund_amount` | Full refund deducted | Most conservative | Night: `-₹34.44/ord`; Day: `+₹86.76/ord`. |
| **Experiment Night Orders / User** | `Night Orders in Group / Assigned Users in Group` | ITT metric (`customer_id` unit) | All 42,000 assigned users (`FD: 21,098`, `Ctrl: 20,902`) | Never uses orders as randomized units. |
