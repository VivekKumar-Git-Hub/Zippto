# Zippto Night Owl — Complete Analytical Report

**Problem Statement:** Are Zippto's midnight-to-4 AM IST orders profitable, and does free delivery generate enough incremental value to justify its cost?  
**Dataset:** `zippto_night_owl_v1.1.zip` (16 weeks: 3 Aug – 22 Nov 2026 IST; Night launch: 28 Sep 2026 00:00 IST)  
**Deliverables Index:** [One-Page CFO Memo](CFO_MEMO.md) • [Data Dictionary](DATA_DICTIONARY.md) • [AI Judgment Log](AI_JUDGMENT.md) • [All 12 SQL Queries](../sql/12_questions.sql)

---

## Executive Summary

- **Verdict:** **Modify & Restrict** — End the free-delivery waiver immediately, keep night delivery in **Bengaluru & Mumbai** (profitable at ₹25 delivery fee), and pause or consolidate **Hyderabad & Gurugram**.
- **Headline night unit economics (Weeks 9–16, n = 29,343):** **-₹21.52/order** (**-₹6,31,513** total loss) vs **+₹97.17/order** (**+₹1.40 Cr**) during the day.
- **Hidden profit switch:** In the **Control group (₹25 fee)**, **Bengaluru is +₹10.58/order (+₹50,076)** and **Mumbai is +₹4.31/order (+₹17,513)** — both already margin-positive!
- **Free-delivery experiment:** Headline **+14.85%** lift decayed **-4.26 pp/week** from **+36.57% (W9)** to **-0.03% (W16, p = 0.994)** — a classic novelty effect that destroyed **-₹2,63,248** in variable contribution margin.

---

## M1: Data Quality Audit & Cleaning Summary

| Data Issue | Rows Affected | Cleaning Action | Before | After |
|---|---:|---|---:|---:|
| Duplicate `order_id` rows | **3,702** | Deduplicated by `order_id` (keep first; 0 semantic diffs post-normalization). Exact full-row dedup would miss 2,569 dirty re-emissions. | 340,249 | 336,547 |
| Test / QA orders (`is_test=True`, `C_TEST_QA`) | **900** | Removed post-dedup (917 raw rows; 17 overlapped duplicates). | 336,547 | 335,647 |
| Mixed UTC & IST timestamps (`legacy_pos`) | **102,224** | Parsed `'Z'` timestamps as UTC and converted to `Asia/Kolkata` (+05:30). Kept raw timestamp + `is_utc` flag. **0 overlap** between raw UTC 00–03 and IST 00–03 night windows! | 340,249 | 340,249 |
| Inconsistent city spellings | **102,359** | Standardized 13 strings → 4 canonical cities (`BLR/Bangalore/bengaluru → Bengaluru`, `Bombay/mumbai → Mumbai`, `Gurgaon/gurugram → Gurugram`, `Hyd/hyderabad → Hyderabad`). 0 mismatches vs `stores.city`. | 13 variants | 4 cities |
| Negative refund rows (`-R` suffix) | **10,005** | Separated (NOT deleted!), stripped `-R`, aggregated positive `refund_amount` onto parent delivered order (100% matched, 0 orphans). | 335,647 | 316,981 |
| Cancelled orders (`delivered_minutes` null) | **8,661** | Preserved in `clean_orders_cancelled`; excluded from delivered KPIs. | 325,642 | 316,981 |

---

## M2: Unit Economics Analysis (Post-Launch, W9–W16)

Formula per `cost_sheet.json`:  
$$\text{Contribution Margin} = \big[0.22 \times (\text{GMV} - \text{Discount}) + \text{Delivery Fee}\big] - \text{Rider} - \text{Packaging (₹7)} - \text{Night Store Alloc}$$

| Metric (INR / Order) | Night (n=29,343) | Day (n=144,383) | Night Control (₹25) | Night Free Del (₹0) |
|---|---:|---:|---:|---:|
| Gross GMV (AOV) | ₹475.08 | ₹575.30 | ₹474.54 | ₹475.54 |
| Discount | ₹10.84 | ₹11.73 | ₹10.97 | ₹10.73 |
| 22% Gross Margin on Goods | ₹102.13 | ₹123.99 | ₹101.99 | ₹102.26 |
| Delivery Fee | ₹11.58 | ₹15.00 | ₹25.00 | ₹0.00 |
| **Net Revenue** | **₹113.71** | **₹138.99** | **₹126.99** | **₹102.26** |
| Rider Cost | -₹58.00 | -₹34.81 | -₹58.00 | -₹58.00 |
| Packaging Cost | -₹7.00 | -₹7.00 | -₹7.00 | -₹7.00 |
| **CM Before Fixed Store Cost** | **+₹48.71** | **+₹97.17** | **+₹61.99** | **+₹37.26** |
| Night Store Cost Alloc (896 × ₹2,300) | -₹70.23 | ₹0.00 | -₹70.30 | -₹70.17 |
| **CM / Order (Primary v1)** | **-₹21.52** | **+₹97.17** | **-₹8.31** | **-₹32.91** |
| *Sensitivity v2 (22% post-refund GM)* | *-₹24.36* | *+₹94.88* | *-₹11.17* | *-₹35.74* |
| *Sensitivity v3 (full refund deducted)* | *-₹34.44* | *+₹86.76* | *-₹21.29* | *-₹45.78* |

**Key City Economics (Control vs Free Delivery):**

| City | Avg Orders / Store-Night | Control CM/Ord (₹25 Fee) | Free Del CM/Ord (₹0 Fee) | Blended Night CM/Ord | Profitable Store-Nights |
|---|---:|---:|---:|---:|---:|
| **Bengaluru** | **45.0** | **+₹10.58** (+₹50,076) | -₹12.72 (-₹67,891) | -₹1.77 | 98 / 224 (43.8%) |
| **Mumbai** | **40.1** | **+₹4.31** (+₹17,513) | -₹20.78 (-₹1,01,935) | -₹9.41 | 42 / 224 (18.8%) |
| **Gurugram** | 23.4 | -₹37.14 (-₹88,580) | -₹61.95 (-₹1,76,800) | -₹50.65 | 0 / 224 (0.0%) |
| **Hyderabad** | 22.6 | -₹38.24 (-₹92,000) | -₹64.74 (-₹1,71,896) | **-₹52.14** | 1 / 224 (0.4%) |

![Night Unit Economics Waterfall](charts/04_night_unit_economics_waterfall.png)
![Night CM by City](charts/01_night_cm_by_city.png)
![Hourly Contribution Margin](charts/03_hourly_cm.png)

---

## M3: All 12 Business Questions — Verified Answer Table

Full executable SQL is in [`sql/12_questions.sql`](../sql/12_questions.sql).

| # | Question | Verified Answer | Notes |
|---:|---|---|---|
| **1** | Delivered orders after cleaning (16 weeks) | **316,981** | 143,255 pre-launch + 173,726 post-launch |
| **2** | Net GMV by city since launch (ranked) | **1. Bengaluru:** ₹3,21,23,771.74<br>**2. Mumbai:** ₹2,91,64,027.49<br>**3. Gurugram:** ₹1,70,17,372.66<br>**4. Hyderabad:** ₹1,68,15,852.52 | GMV − refunded GMV on delivered orders |
| **3** | Night order share since launch (%) | **16.89%** | 29,343 / 173,726 orders (00:00–03:59 IST) |
| **4** | AOV (GMV) night vs day since launch | **Night:** ₹475.08 \| **Day:** ₹575.30 | Night basket is ₹100.22 (-17.4%) smaller |
| **5** | On-time % (≤ promised) night vs day | **Night:** 80.31% \| **Day:** 66.58% | SLA-shift illusion: promised **15m** night vs **10m** day (actual mean **12.51m** vs **9.12m**) |
| **6** | Contribution margin / order (since launch) | **Night:** -₹21.52 \| **Day:** +₹97.17 | Includes all 896 store-nights (₹20,60,800; 0 zero-order nights) |
| **7** | Most negative CM / night order city | **Hyderabad (-₹52.14/order)** | Gurugram close second (-₹50.65/order) |
| **8** | Night repeat rate (2+ night orders) | **85.72%** | 7,687 / 8,968 unique night buyers |
| **9** | Refund rate (refunded GMV / GMV) | **Night:** 2.72% \| **Day:** 1.81% | Count-based: 4.62% night vs 2.99% day |
| **10** | Duplicate order rows removed | **3,702** | 1,133 exact + 2,569 dirty re-emits (3,685 non-test + 17 test) |
| **11** | Raw rows with timestamps in UTC | **102,224** | 100% of `source_system='legacy_pos'` (ISO `'Z'`) |
| **12** | Experiment: night orders/user & % lift | **Free Delivery:** 0.7467 (15,754 / 21,098)<br>**Control:** 0.6501 (13,589 / 20,902)<br>**Lift:** **+14.85%** | Decayed to **-0.03%** by Week 16! |

---

## M4: Experiment Readout — Free Delivery vs Control

- **Randomization unit:** `customer_id` (42,000 assigned on `2026-09-28`).
- **Balance:** SRM `p = 0.3389` (Pass), City `p = 0.4925` (Pass), Pre-launch orders/user `p = 0.8257` (Pass), Pre-launch GMV/user `p = 0.5337` (Pass). Slight baseline imbalance noted on tenure (`253.6` vs `256.6` days, `p = 0.0088`) and pre-launch active rate (`86.82%` vs `85.77%`, `p = 0.0018`).
- **Customer-level outcomes (all orders clustered at user level):**
  - Night conversion rate: `21.53%` vs `21.18%` (`+0.35 pp`, 95% bootstrap CI `[-0.42, +1.11]`, **`p = 0.3773`, NOT significant**)
  - Night orders / assigned user: `0.7467` vs `0.6501` (`+0.0966`, CI `[+0.0678, +0.1255]`, `p = 1.66e-10`)
  - Night AOV (cluster-bootstrapped): `₹475.54` vs `₹474.54` (`+₹0.99`, CI `[-3.97, +5.95]`, **`p = 0.7021`, NOT significant**)
  - Night variable CM / assigned user: `₹27.82` vs `₹40.30` (**-₹12.48/user**, `-30.96%`, `p = 5.50e-48`) → **-₹2,63,248 destroyed!**
  - Total CM / assigned user (Day+Night): `₹311.97` vs `₹326.13` (**-₹14.16/user**, `p = 8.43e-06`)
- **Weekly novelty decay:** `-4.26 pp/week` (`R² = 0.814, p = 0.0022`), decaying from **+36.57% (W9)** to **-0.03% (W16, p = 0.994)**.

![Weekly Experiment Lift](charts/02_experiment_weekly_lift.png)

---

## Bonus A: Daytime Behaviour (Halo Effect Check)

- Post-launch daytime orders/user: Night buyers `3.439` vs Non-night `3.437` (`p = 0.960`).
- Pre-launch baseline (W1–8): Night buyers `3.454` vs Non-night `3.399` (`p = 0.130`).
- **Difference-in-Differences estimate:** **-0.053 orders/user (`p = 0.0889`, NOT significant)**. Night adoption does not drive incremental daytime ordering.

## Bonus B: 4-Week Night Demand Forecast (Weeks 17–20)

- **14-day holdout CV RMSE:** Naive Mean `30.79` | DOW Seasonal `29.34` | OLS Trend+DOW `26.70` | Last 4-Week DOW `23.96`.
- **Weekly forecast (OLS + DOW):** `W17: 3,436` [95% PI: 3,294–3,577] • `W18: 3,384` [3,242–3,526] • `W19: 3,332` [3,191–3,474] • `W20: 3,280` [3,139–3,422].
- **Limitations:** Only 8 weeks of night history; launch novelty spike in W9–W11 induces a slight downward linear slope (`-1.05 orders/day`); no annual/holiday seasonality.

![4-Week Night Demand Forecast](charts/05_night_demand_forecast.png)
