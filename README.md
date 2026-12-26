# Zippto Night Owl Analytics

**Are Zippto's midnight–4 AM IST orders making or losing money, and does free delivery generate incremental business value?**

An end-to-end Data Analytics, Unit Economics, Experimentation, Full-Stack (Java 21 / Spring Boot 3 + React / Vite / Tailwind / Recharts), and Grounded GenAI (**Ask the Data**) solution built on the `zippto_night_owl_v1.1` dataset (340,249 raw rows → 316,981 cleaned delivered orders over 16 weeks).

---

## Executive Verdict

**MODIFY & RESTRICT** — Do not kill night delivery everywhere, and do not subsidize it with free delivery.
1. **End the ₹25 free-delivery waiver immediately:** Headline lift (+14.85%) was a **novelty effect** that decayed at **-4.26 pp/week** to **-0.03% in Week 16 (p = 0.994)** while destroying **-₹2.63 L** in variable contribution margin.
2. **Keep Bengaluru & Mumbai:** Both are **already margin-positive** at full ₹25 delivery fee (**+₹10.58/ord** and **+₹4.31/ord** in Control).
3. **Pause or consolidate Hyderabad & Gurugram:** Both remain underwater even at full ₹25 fee (**-₹38.24** and **-₹37.14/ord**) because volume (~23 orders/store-night) sits far below the **37.1** break-even threshold.

See the [One-Page CFO Memo](reports/CFO_MEMO.md), [Full Analytical Report](reports/FULL_REPORT.md), [Data Dictionary](reports/DATA_DICTIONARY.md), and [AI Judgment Log](reports/AI_JUDGMENT.md).

---

## Requirements Tracker

| ID | Requirement | Status | Artifact |
|---|---|---|---|
| **M1** | Data quality audit (duplicates, city spellings, UTC→IST, refunds, test orders) | Done | `scripts/04_full_analytics.py`, `data/analytics/data_quality_report.json` |
| **M2** | Unit economics (night vs day, hour/city, store-nights, sensitivity checks) | Done | `data/analytics/unit_economics.json`, Dashboard Unit Economics page |
| **M3** | All 12 business questions with verified SQL | Done | `sql/12_questions.sql`, `data/analytics/business_questions_12.json` |
| **M4** | Experiment readout (randomization, bootstrap 95% CIs, novelty decay) | Done | `data/analytics/experiment_analysis.json`, Dashboard Experiment page |
| **M5** | Interactive dashboard with mandatory KPIs, filters & drill-downs | Done | `frontend/` (9 pages, live SQL filtering) |
| **M6** | One-page CFO memo | Done | `reports/CFO_MEMO.md` |
| **M7** | Honest AI judgment documentation | Done | `reports/AI_JUDGMENT.md` |
| **Bonus** | Daytime halo (DiD), 4-week demand forecast, Ask the Data chat | Done | `backend/.../AskDataService.java`, `reports/FULL_REPORT.md` |

---

## Architecture

```
Raw Dataset (9 files)
   └─▶ Python ETL & Stats (Pandas, NumPy, SciPy, Matplotlib)
          ├─▶ Cleaned CSVs (data/cleaned/) + Verified JSON Artifacts (data/analytics/)
          ├─▶ SQLite Analytical Mirror (data/zippto.db) — zero-config local run
          └─▶ PostgreSQL Schema & Loader (sql/schema.sql, scripts/ingest_postgres.py)
                  └─▶ Java 21 / Spring Boot 3.4 REST API (backend/)
                         └─▶ React 18 + Vite + Tailwind + Recharts BI Dashboard (frontend/)
```

### API Endpoints
- `GET /api/health`
- `GET /api/dashboard/overview` (supports `city`, `hourBand`, `week`, `experimentGroup`, `segment`, `sinceLaunch`)
- `GET /api/dashboard/orders` • `GET /api/dashboard/gmv` • `GET /api/dashboard/margins`
- `GET /api/dashboard/city-performance` • `GET /api/dashboard/hourly-performance`
- `GET /api/dashboard/customer-retention` • `GET /api/dashboard/refunds`
- `GET /api/dashboard/questions` • `GET /api/dashboard/data-quality`
- `GET /api/experiment/summary` • `GET /api/experiment/weekly-impact`
- `GET /api/forecast/night-demand` • `GET /api/bonus/daytime-behaviour`
- `POST /api/ask-data` (read-only SQL router + optional server-side `GEMINI_API_KEY` synthesis)

---

## Quick Start (Reproduce Locally)

1. **Place the authorized dataset** (`zippto_night_owl_v1.1.zip`) in `data/raw/` and extract to `data/raw/extracted/`.
2. **Run ETL, SQL build, statistics, forecasting & charts:**
   ```bash
   python scripts/04_full_analytics.py
   ```
   *(Optional PostgreSQL load)*:
   ```bash
   set DATABASE_URL=postgresql://user:pass@localhost:5432/zippto
   python scripts/ingest_postgres.py
   ```
3. **Test & run Spring Boot backend (Java 21/22 + Maven):**
   ```bash
   mvn -f backend/pom.xml test
   mvn -f backend/pom.xml spring-boot:run
   ```
   *(Optional PostgreSQL mode: `SPRING_PROFILES_ACTIVE=postgres`, configured via `.env.example`.)*
4. **Run React dashboard:**
   ```bash
   npm --prefix frontend install
   npm --prefix frontend run dev
   ```
   Open `http://localhost:5173`.

---

## Security & Secrets
- All API keys (`GEMINI_API_KEY`, `DATABASE_URL`, `DB_PASSWORD`) live exclusively in environment variables (see `.env.example`).
- `Ask the Data` uses a curated, read-only SQL intent router — zero dynamic SQL concatenation from user input, zero write access, and explicit rejection of SQL-injection patterns.
- No restricted raw data files or credentials are committed to Git.
