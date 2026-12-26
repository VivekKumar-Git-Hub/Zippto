# End-to-End 4-Way Reconciliation & Validation Report

Compares **Python (Pandas)** ↔ **SQLite SQL** (mirror of PostgreSQL `analytics.*`) ↔ **Spring Boot REST API** (directly powering the **React Dashboard**).

| KPI | Python | SQL | Spring Boot API / Dashboard | Tolerance | Status |
|---|---:|---:|---:|---:|---|
| Delivered Orders (16w) | `316981` | `316981` | `316981` | ±0 | PASS |
| Delivered Orders (W9–16) | `173726` | `173726` | `173726` | ±0 | PASS |
| Night Orders (W9–16) | `29343` | `29343` | `29343` | ±0 | PASS |
| Night Order Share (%) | `16.89` | `16.89` | `16.89` | ±0.01 | PASS |
| Gross GMV (W9–16, INR) | `97003805.44` | `97003805.44` | `97003805.44` | ±0.1 | PASS |
| Net GMV (W9–16, INR) | `95121024.41` | `95121024.41` | `95121024.41` | ±0.1 | PASS |
| Night Gross AOV (INR) | `475.08` | `475.08` | `475.08` | ±0.02 | PASS |
| Day Gross AOV (INR) | `575.3` | `575.3` | `575.3` | ±0.02 | PASS |
| Night On-Time (%) | `80.31` | `80.31` | `80.31` | ±0.02 | PASS |
| Day On-Time (%) | `66.58` | `66.58` | `66.58` | ±0.02 | PASS |
| Night CM / Order (INR) | `-21.52` | `-21.52` | `-21.52` | ±0.02 | PASS |
| Day CM / Order (INR) | `97.17` | `97.17` | `97.17` | ±0.02 | PASS |
| Bengaluru Control Night CM/Ord | `10.58` | `10.58` | `10.58` | ±0.02 | PASS |
| Hyderabad Night CM/Ord | `-52.14` | `-52.14` | `-52.14` | ±0.02 | PASS |
| Night Repeat Rate (%) | `85.72` | `85.72` | `85.72` | ±0.02 | PASS |
| Overall Repeat Rate (%) | `84.4` | `84.4` | `84.4` | ±0.02 | PASS |
| Night Refund Rate (GMV %) | `2.72` | `2.72` | `2.72` | ±0.02 | PASS |
| Day Refund Rate (GMV %) | `1.81` | `1.81` | `1.81` | ±0.02 | PASS |
| Duplicates Removed (Raw) | `3702` | `3702` | `3702` | ±0 | PASS |
| Raw UTC Rows | `102224` | `102224` | `102224` | ±0 | PASS |

## Additional Endpoint & Contract Checks
- **Dynamic CFO Verdict:** `Modify & Restrict` (Most resilient: `Bengaluru`, Least profitable: `Hyderabad`, Keep at ₹25: `['Bengaluru', 'Mumbai']`, Pause/Consolidate: `['Gurugram', 'Hyderabad']`)
- **CFO Memo PDF Endpoint (`/api/reports/cfo-memo.pdf`):** HTTP `200` (`6,981` bytes, `application/pdf`)
- **Experiment ITT Lift (API):** `14.85%` (`W16`: `-0.03%`)
- **Overall Reconciliation Status:** **ALL CHECKS PASSED**