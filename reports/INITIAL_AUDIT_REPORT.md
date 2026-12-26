# Initial Technical & Analytical Audit Report (Zippto Night Owl)

**Date:** 26 December 2026  
**Scope:** End-to-end audit of Python ETL/analytics, SQLite/PostgreSQL schema, 12 SQL queries, Spring Boot 3.4 backend, React + Vite frontend, Ask the Data, and reports.

## 1. Correctly Implemented Features
- Raw dataset preserved untouched in `data/raw/extracted/` (all 9 files verified).
- UTC→IST conversion correctly shifts all `102,224` `legacy_pos` ISO-8601 `'Z'` rows before applying `00:00–03:59:59 IST` night classification and `>= 2026-09-28 00:00 IST` launch filter.
- `order_id` deduplication removes all `3,702` duplicates (catching `2,569` dirty re-emissions missed by full-row dedup), verified with 0 semantic differences post-normalization.
- `cost_sheet.json` formula (`0.22 × (GMV - discount) + delivery_fee`) implemented accurately with 3 refund sensitivity variants (`v1`, `v2`, `v3`).
- SQLite DB and PostgreSQL DDL both include `clean_store_nights` for all 896 store-nights (explicitly supporting zero-order store-nights without dividing by zero).
- Spring Boot tests pass (`4/4`) and `AskDataService` blocks unsafe SQL-injection patterns.

## 2. Issues Identified & Remediation Plan

| # | Area | Severity | Issue Found | Fix Applied |
|---:|---|---|---|---|
| 1 | **Executive Overview (`M5 / M3`)** | **Critical** | Displayed a single "Repeat Customer Rate" card (`84.40%` overall) instead of separating **Night Repeat Rate (`85.72%`, Q8)** from **Overall Repeat Rate (`84.40%`)**. | Returned both metrics separately from `DashboardRepository.getOverview()` and displayed two clearly labeled KPI cards with formulas & denominators. |
| 2 | **Hardcoded CFO Verdict (`M5 / M6`)** | **High** | `OverviewPage.jsx` hardcoded `"₹21.52/order (-₹6.32 L)"`, city Control CM values, and verdict prose in JSX. | Built dynamic `cfoVerdict` computed server-side from live DB + `unit_economics.json` + `experiment_analysis.json`, with conditional recommendation logic. |
| 3 | **Hardcoded Values (`ExperimentPage`, `DataQualityPage`)** | **High** | `ExperimentPage` hardcoded `+14.85%`, `0.7467 vs 0.6501`, and `15,754`; `DataQualityPage` hardcoded `3,702` and `102,224`. | Replaced every hardcoded metric with live props from API payloads. |
| 4 | **Experiment Completeness (`M4`)** | **Medium** | Missing `Night Net GMV/user`, `Refund INR/user`, `Total GMV/user`, `Total Net GMV/user`, refund rate comparison, nonparametric `Mann-Whitney U` cross-check, and explicit non-significance wording guidance. | Added all missing metrics, Mann-Whitney U p-values, refund comparison, and test-selection rationale in `experiment_analysis.json` & `ExperimentPage.jsx`. |
| 5 | **City Normalization Verification (`M1`)** | **Medium** | Audit note flagged a potential `1,002,359` count exceeding raw row count (`340,249`). | Independently verified across ALL 4 CSVs with a `city` column: `orders.csv` has **102,359** raw non-canonical rows (`101,238` post-dedup; `100,969` non-test post-dedup). `customers.csv`, `stores.csv`, and `riders.csv` have **0**. Added explicit per-source table to `data_quality_report.json` and UI. |
| 6 | **City Performance Table (`M5`)** | **Medium** | Missing **night order share %**, **night repeat rate**, **overall repeat rate**, and dynamic **recommended city action badge** (`Keep / Maintain` vs `Pause / Consolidate`). | Extended `DashboardRepository.getCityPerformance()` SQL and updated `CityPerformancePage.jsx`. |
| 7 | **Filter Integrity & Active Context (`M5`)** | **Medium** | Selecting `hourBand='00-04 Night'` with `segment='day'` allowed contradictory 0-row state; `OrdersRevenuePage` ignored `sinceLaunch` toggle; no active filter context banner. | Added auto-sync/guardrail preventing contradictory `hourBand` ↔ `segment` states, added active filter context bar, and added AOV & Refund trend charts. |
| 8 | **KPI Tooltips & SLA Breach (`M2 / M5`)** | **Medium** | KPI cards lacked hover tooltips showing formula, numerator/denominator, and population; SLA Breach % (`100 - on_time_pct`) not explicitly shown. | Added accessible formula tooltips on every KPI card and SLA Breach % on Overview & Orders pages. |
| 9 | **Ask the Data (`GenAI`)** | **Medium** | `AskDataService` had some static numbers inside SQL/answer text (`21098.0`, `20902.0`). | Rewrote to compute denominators directly from `dim_experiment_assignment`, format live SQL results into answers, add Hyderabad/expansion intents, and return structured `supportingMetrics` cards. |
| 10 | **Downloadable PDF Memo (`M6`)** | **Medium** | CFO Memo existed only as Markdown (`CFO_MEMO.md`). | Generated a genuine 1-page formatted PDF (`reports/Zippto_Night_Owl_CFO_Memo.pdf`) using ReportLab, exposed via `GET /api/reports/cfo-memo.pdf` and dashboard download button. |
| 11 | **Automated Tests & 4-Way Audit** | **Medium** | Only 4 Spring Boot unit tests existed; no Python test suite (boundaries, zero-order store-nights, bootstrap) or 4-way reconciliation doc. | Added `scripts/test_analytics_audit.py`, expanded Spring Boot JUnit tests, and built `scripts/05_reconciliation_audit.py` producing `reports/VALIDATION_REPORT.md`. |
