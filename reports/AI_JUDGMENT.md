# Zippto Night Owl — AI Judgment & Verification Log (M7)

This document honestly records where AI assisted during development, how every analytical output was independently verified, and **specific real mistakes/traps caught and corrected** during the build.

---

## 1. Where AI Helped

- **Data exploration & cleaning automation:** Accelerated writing `scripts/01_inspect_data.py`, `scripts/02_deep_audit.py`, and `scripts/04_full_analytics.py` to profile all 9 source files (340,249 raw order rows) and generate reproducible cleaned tables.
- **Database & SQL engineering:** Drafted the PostgreSQL schema (`sql/schema.sql`), SQLite analytical mirror (`data/zippto.db`), and all 12 business-question SQL queries (`sql/12_questions.sql`).
- **Statistical testing & forecasting:** Implemented customer-level Welch t-tests, chi-square SRM/balance checks, vectorized cluster-aware bootstrap 95% confidence intervals, linear novelty-decay regression, Difference-in-Differences (Bonus A), and 14-day holdout forecast evaluation (Bonus B).
- **Full-stack application scaffolding:** Built the Java 21 / Spring Boot 3.4 REST API (`backend/`), React + Vite + Tailwind + Recharts executive dashboard (`frontend/`), and the safe read-only `Ask the Data` SQL router.

## 2. How Outputs Were Verified (Human + Automated Checks)

| Layer | Verification Performed | Result |
|---|---|---|
| Raw vs Clean integrity | Automated assertions on row counts, 0 unmapped cities, 0 city-store mismatches, 0 orphan refunds, 0 missing FKs | **PASS** (340,249 → 316,981 delivered) |
| Duplicate invariance | Verified 0 semantic column differences inside duplicate `order_id` groups *after* city & UTC→IST normalization | **PASS** (`[]` diffs) |
| Store-night cost reconciliation | Asserted `SUM(night_store_cost_alloc)` across orders equals `896 × ₹2,300 = ₹20,60,800` within ₹0.01 | **PASS** |
| SQL ↔ Pandas cross-check | Executed all 12 SQL queries in `data/zippto.db` and asserted exact match against independent Pandas calculations | **PASS** (exact match on all 12) |
| Backend integration tests | JUnit 5 `@SpringBootTest` (`DashboardVerificationTest`) asserting Q1, Q3, Q4, Q5, Q6, Q7, and SQL-injection guardrails | **PASS** (4/4 tests) |
| Refund sensitivity check | Computed Contribution Margin under 3 alternative refund treatments (v1 exact cost sheet, v2 22% of post-refund GMV, v3 full refund deducted) | **Headline verdict holds across all 3** |

## 3. Specific Mistakes / Traps Caught & Fixed

### A. Generic Contribution Margin Formula Trap (Critical Business Error)
- **What went wrong:** The initial brief/prompt template wrote:
  `Contribution Margin = GMV − Discounts − Refunds − Rider Cost − Packaging Cost − Night Store Cost`
  followed by the caveat *"inspect the actual cost sheet before implementing."* Using that generic formula would treat **100% of GMV** as Zippto's revenue instead of its **22% retail gross margin**!
- **Impact if uncaught:** Every night order would appear **~₹363 more profitable** than reality, flipping a **-₹21.52/order loss** into a wildly fabricated **+₹340+/order profit** and recommending expansion of a cash-burning business line!
- **How caught & fixed:** Inspected `cost_sheet.json` directly before coding (`"Net revenue = 22% of (GMV - discount) + delivery fee"`), implemented that exact formula as primary, AND added `cm_v2_refund_gm_adj` and `cm_v3_refund_full_adj` as sensitivity columns so management sees the full accounting range.

### B. Exact-Row vs Key-Based Deduplication Trap
- **What would go wrong:** A naive `df.drop_duplicates()` (suggested by standard AI cleaning templates) removes only **1,133** exact full-row duplicates.
- **How caught & fixed:** Auditing column differences within duplicate `order_id`s revealed **3,702** duplicate `order_id` rows — **2,569** of which were re-emitted with dirty `city` spellings (`BLR` vs `Bengaluru`) or differing timestamp formats (`legacy_pos` UTC vs `app` IST). Deduplicating on `order_id` after normalizing and verifying 0 semantic differences removed all 3,702 accurately.

### C. Build Toolchain Mismatch (Engineering Catch)
- **What went wrong:** Running `mvn test` initially failed with `Fatal error compiling: error: release version 21 not supported` because the system default `JAVA_HOME` pointed to Eclipse Adoptium JDK 17 while JDK 22 was installed alongside it at `C:\Program Files\Java\jdk-22`.
- **How caught & fixed:** Checked installed JDK paths, explicitly set `$env:JAVA_HOME = "C:\Program Files\Java\jdk-22"`, and verified all 4 Spring Boot unit tests passed.

### D. Interpreting Headline Experiment & On-Time Metrics
- **Trap avoided:** Stopping at Q12's headline **+14.85%** free-delivery lift or Q5's **80.31% vs 66.58%** on-time % would mislead executives. Human analytical judgment drove two mandatory checks: (1) weekly lift decay (revealing **+36.6% → -0.03%** novelty collapse in W16), and (2) `promised_minutes` stratification (revealing the **15m vs 10m SLA shift** behind night's higher on-time %).

## 4. What AI Cannot Replace
- Checking raw business definitions (`cost_sheet.json`, `questions.md`) before coding formulas.
- Judging statistical vs practical significance (recognizing that a 0.01s `p = 1.66e-10` headline lift is commercially worthless once weekly decay hits 0%).
- Identifying subtle operational nuances like Bengaluru & Mumbai turning profitable *only* in the control arm (`+₹10.58` and `+₹4.31/order`).
