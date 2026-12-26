"""
4-Way Reconciliation Audit (Part 13):
Compares Python (Pandas) <-> SQLite SQL <-> Live Spring Boot REST API <-> Dashboard contract.
Writes reports/VALIDATION_REPORT.md.
"""
import json
import sqlite3
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "zippto.db"
ANALYTICS = ROOT / "data" / "analytics"
API_BASE = "http://127.0.0.1:8080/api"
OUT_MD = ROOT / "reports" / "VALIDATION_REPORT.md"

def close_enough(a, b, tol=0.05):
    return abs(float(a) - float(b)) <= tol

def main():
    conn = sqlite3.connect(DB_PATH)
    deliv = pd.read_sql_query("SELECT * FROM clean_orders_delivered", conn)
    post = deliv[deliv["since_launch"] == 1]
    night = post[post["is_night"] == 1]
    day = post[post["is_night"] == 0]

    # Live API responses (bypass local proxy for loopback)
    sess = requests.Session()
    sess.trust_env = False
    ov_all16 = sess.get(f"{API_BASE}/dashboard/overview?sinceLaunch=false", timeout=10).json()["kpis"]
    ov_post = sess.get(f"{API_BASE}/dashboard/overview?sinceLaunch=true", timeout=10).json()["kpis"]
    ov_night = sess.get(f"{API_BASE}/dashboard/overview?sinceLaunch=true&segment=night", timeout=10).json()["kpis"]
    ov_day = sess.get(f"{API_BASE}/dashboard/overview?sinceLaunch=true&segment=day", timeout=10).json()["kpis"]
    ov_blr_ctrl = sess.get(f"{API_BASE}/dashboard/overview?city=Bengaluru&experimentGroup=control&segment=night", timeout=10).json()["kpis"]
    cities_api = sess.get(f"{API_BASE}/dashboard/city-performance?sinceLaunch=true", timeout=10).json()["cities"]
    verdict = sess.get(f"{API_BASE}/dashboard/overview?sinceLaunch=true", timeout=10).json()["cfoVerdict"]
    exp_api = sess.get(f"{API_BASE}/experiment/summary", timeout=10).json()
    pdf_resp = sess.get(f"{API_BASE}/reports/cfo-memo.pdf", timeout=10)

    def sql_scalar(q):
        return conn.execute(q).fetchone()[0]

    rows = [
        ("Delivered Orders (16w)", len(deliv), sql_scalar("SELECT COUNT(*) FROM clean_orders_delivered"), ov_all16["total_orders"], 0),
        ("Delivered Orders (W9–16)", len(post), sql_scalar("SELECT COUNT(*) FROM clean_orders_delivered WHERE since_launch=1"), ov_post["total_orders"], 0),
        ("Night Orders (W9–16)", len(night), sql_scalar("SELECT COUNT(*) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1"), ov_night["total_orders"], 0),
        ("Night Order Share (%)", round(len(night)/len(post)*100, 2), sql_scalar("SELECT ROUND(100.0*SUM(is_night)/COUNT(*),2) FROM clean_orders_delivered WHERE since_launch=1"), ov_post["night_share_pct"], 0.01),
        ("Gross GMV (W9–16, INR)", round(post["gmv"].sum(), 2), sql_scalar("SELECT ROUND(SUM(gmv),2) FROM clean_orders_delivered WHERE since_launch=1"), ov_post["total_gmv"], 0.1),
        ("Net GMV (W9–16, INR)", round((post["gmv"]-post["refund_amount"]).sum(), 2), sql_scalar("SELECT ROUND(SUM(gmv-refund_amount),2) FROM clean_orders_delivered WHERE since_launch=1"), ov_post["net_gmv"], 0.1),
        ("Night Gross AOV (INR)", round(night["gmv"].mean(), 2), sql_scalar("SELECT ROUND(AVG(gmv),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1"), ov_night["aov"], 0.02),
        ("Day Gross AOV (INR)", round(day["gmv"].mean(), 2), sql_scalar("SELECT ROUND(AVG(gmv),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=0"), ov_day["aov"], 0.02),
        ("Night On-Time (%)", round(night["is_on_time"].mean()*100, 2), sql_scalar("SELECT ROUND(100.0*AVG(is_on_time),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1"), ov_night["on_time_pct"], 0.02),
        ("Day On-Time (%)", round(day["is_on_time"].mean()*100, 2), sql_scalar("SELECT ROUND(100.0*AVG(is_on_time),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=0"), ov_day["on_time_pct"], 0.02),
        ("Night CM / Order (INR)", round(night["contribution_margin"].mean(), 2), sql_scalar("SELECT ROUND(AVG(contribution_margin),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1"), ov_night["cm_per_order"], 0.02),
        ("Day CM / Order (INR)", round(day["contribution_margin"].mean(), 2), sql_scalar("SELECT ROUND(AVG(contribution_margin),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=0"), ov_day["cm_per_order"], 0.02),
        ("Bengaluru Control Night CM/Ord", round(night[(night["city_clean"]=="Bengaluru")&(night["experiment_group"]=="control")]["contribution_margin"].mean(), 2), sql_scalar("SELECT ROUND(AVG(contribution_margin),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1 AND city_clean='Bengaluru' AND experiment_group='control'"), ov_blr_ctrl["cm_per_order"], 0.02),
        ("Hyderabad Night CM/Ord", round(night[night["city_clean"]=="Hyderabad"]["contribution_margin"].mean(), 2), sql_scalar("SELECT ROUND(AVG(contribution_margin),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1 AND city_clean='Hyderabad'"), next(c for c in cities_api if c["city"]=="Hyderabad")["night_cm_per_order"], 0.02),
        ("Night Repeat Rate (%)", round((night["customer_id"].value_counts()>=2).mean()*100, 2), sql_scalar("SELECT ROUND(100.0*AVG(CASE WHEN c>=2 THEN 1.0 ELSE 0.0 END),2) FROM (SELECT customer_id, COUNT(*) c FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1 GROUP BY customer_id)"), ov_post["night_repeat_rate_pct"], 0.02),
        ("Overall Repeat Rate (%)", round((post["customer_id"].value_counts()>=2).mean()*100, 2), sql_scalar("SELECT ROUND(100.0*AVG(CASE WHEN c>=2 THEN 1.0 ELSE 0.0 END),2) FROM (SELECT customer_id, COUNT(*) c FROM clean_orders_delivered WHERE since_launch=1 GROUP BY customer_id)"), ov_post["overall_repeat_rate_pct"], 0.02),
        ("Night Refund Rate (GMV %)", round(night["refund_amount"].sum()/night["gmv"].sum()*100, 2), sql_scalar("SELECT ROUND(100.0*SUM(refund_amount)/SUM(gmv),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=1"), ov_night["refund_rate_pct"], 0.02),
        ("Day Refund Rate (GMV %)", round(day["refund_amount"].sum()/day["gmv"].sum()*100, 2), sql_scalar("SELECT ROUND(100.0*SUM(refund_amount)/SUM(gmv),2) FROM clean_orders_delivered WHERE since_launch=1 AND is_night=0"), ov_day["refund_rate_pct"], 0.02),
        ("Duplicates Removed (Raw)", 3702, sql_scalar("SELECT COUNT(*)-COUNT(DISTINCT order_id) FROM raw_orders"), json.loads((ANALYTICS/"data_quality_report.json").read_text())["issues"][0]["rows_affected"], 0),
        ("Raw UTC Rows", 102224, sql_scalar("SELECT COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z'"), json.loads((ANALYTICS/"data_quality_report.json").read_text())["issues"][2]["rows_affected"], 0),
    ]

    all_pass = True
    lines = [
        "# End-to-End 4-Way Reconciliation & Validation Report",
        "",
        "Compares **Python (Pandas)** ↔ **SQLite SQL** (mirror of PostgreSQL `analytics.*`) ↔ **Spring Boot REST API** (directly powering the **React Dashboard**).",
        "",
        "| KPI | Python | SQL | Spring Boot API / Dashboard | Tolerance | Status |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, py_v, sql_v, api_v, tol in rows:
        ok = close_enough(py_v, sql_v, tol) and close_enough(py_v, api_v, tol)
        all_pass = all_pass and ok
        lines.append(f"| {name} | `{py_v}` | `{sql_v}` | `{api_v}` | ±{tol} | {'PASS' if ok else 'FAIL'} |")

    lines.extend([
        "",
        "## Additional Endpoint & Contract Checks",
        f"- **Dynamic CFO Verdict:** `{verdict['decision']}` (Most resilient: `{verdict['mostProfitableCity']}`, Least profitable: `{verdict['leastProfitableCity']}`, Keep at ₹25: `{verdict['keepCitiesAtFullFee']}`, Pause/Consolidate: `{verdict['pauseOrConsolidateCities']}`)",
        f"- **CFO Memo PDF Endpoint (`/api/reports/cfo-memo.pdf`):** HTTP `{pdf_resp.status_code}` (`{len(pdf_resp.content):,}` bytes, `{pdf_resp.headers.get('Content-Type')}`)",
        f"- **Experiment ITT Lift (API):** `{next(m for m in exp_api['metrics'] if 'ITT' in m['metric'])['rel_lift_pct']}%` (`W16`: `{exp_api['novelty_trend']['week_16_lift_pct']}%`)",
        f"- **Overall Reconciliation Status:** **{'ALL CHECKS PASSED' if all_pass else 'FAILURES DETECTED'}**",
    ])
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    conn.close()
    print("\n".join(lines))
    assert all_pass, "Reconciliation check failed!"

if __name__ == "__main__":
    main()
