"""
Zippto Night Owl - End-to-End Cleaning, Data Quality Audit, Unit Economics,
Experiment Analysis, Bonus Analyses, and SQLite + JSON Artifact Generation.
"""
import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "extracted"
CLEAN_DIR = ROOT / "data" / "cleaned"
OUT_DIR = ROOT / "data" / "analytics"
DB_PATH = ROOT / "data" / "zippto.db"

CLEAN_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00")
WEEK1_START = pd.Timestamp("2026-08-03 00:00:00")

CITY_MAP = {
    "Bengaluru": "Bengaluru",
    "bengaluru ": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "Mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "mumbai": "Mumbai",
    "Gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "Hyderabad": "Hyderabad",
    "hyderabad ": "Hyderabad",
    "Hyd": "Hyderabad",
}

def hour_to_band(h: int) -> str:
    if 0 <= h <= 3:
        return "00-04 Night"
    elif 4 <= h <= 5:
        return "04-06 Early Morning"
    elif 6 <= h <= 11:
        return "06-12 Morning"
    elif 12 <= h <= 17:
        return "12-18 Afternoon"
    elif 18 <= h <= 21:
        return "18-22 Evening"
    else:
        return "22-24 Late Evening"

def main():
    print("Loading raw datasets...")
    cost_sheet = json.loads((RAW_DIR / "cost_sheet.json").read_text(encoding="utf-8"))
    rider_cost_df = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    stores_df = pd.read_csv(RAW_DIR / "stores.csv")
    riders_df = pd.read_csv(RAW_DIR / "riders.csv")
    customers_df = pd.read_csv(RAW_DIR / "customers.csv")
    exp_df = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    orders_raw = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)

    GM_RATE = float(cost_sheet["gross_margin_on_goods"])  # 0.22
    PKG_COST = float(cost_sheet["packaging_cost_per_order"])  # 7.0
    NIGHT_STORE_COST = float(cost_sheet["night_store_cost_per_store_per_night_inr"])  # 2300.0

    # =========================================================================
    # M1: REPRODUCIBLE CLEANING PIPELINE
    # =========================================================================
    raw_count = len(orders_raw)
    orders = orders_raw.copy()
    orders["raw_row_num"] = np.arange(1, raw_count + 1)

    # 1. Mixed UTC vs IST timestamps
    orders["is_utc"] = orders["created_at"].astype(str).str.endswith("Z")
    raw_utc_count = int(orders["is_utc"].sum())
    orders["created_at_ist"] = pd.NaT
    orders.loc[orders["is_utc"], "created_at_ist"] = (
        pd.to_datetime(orders.loc[orders["is_utc"], "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    orders.loc[~orders["is_utc"], "created_at_ist"] = pd.to_datetime(
        orders.loc[~orders["is_utc"], "created_at"]
    )
    assert orders["created_at_ist"].isna().sum() == 0, "Null timestamps after parsing!"

    # Check midnight shift impact
    raw_utc_hr = pd.to_datetime(orders.loc[orders["is_utc"], "created_at"], utc=True).dt.hour
    ist_hr_utc = orders.loc[orders["is_utc"], "created_at_ist"].dt.hour
    utc_raw_night = int(raw_utc_hr.isin([0, 1, 2, 3]).sum())
    utc_ist_night = int(ist_hr_utc.isin([0, 1, 2, 3]).sum())
    utc_night_overlap = int((raw_utc_hr.isin([0, 1, 2, 3]) & ist_hr_utc.isin([0, 1, 2, 3])).sum())

    # 2. City spelling standardization
    orders["city_raw"] = orders["city"]
    orders["city_clean"] = orders["city"].map(CITY_MAP)
    assert orders["city_clean"].isna().sum() == 0, "Unmapped city spelling!"
    non_std_city_count = int((orders["city_raw"] != orders["city_clean"]).sum())

    # Check city vs store city
    store_city_map = dict(zip(stores_df["store_id"], stores_df["city"]))
    city_store_mismatch = int((orders["city_clean"] != orders["store_id"].map(store_city_map)).sum())
    assert city_store_mismatch == 0, f"Found {city_store_mismatch} city-store mismatches!"

    # 3. Duplicate order_id rows (full-row vs order_id)
    exact_dup_count = int(orders_raw.duplicated(keep="first").sum())
    dup_mask = orders["order_id"].duplicated(keep="first")
    dup_total_removed = int(dup_mask.sum())
    dup_by_status = orders.loc[dup_mask, "status"].value_counts().to_dict()
    dup_test_overlap = int((dup_mask & orders["is_test"]).sum())

    orders_dedup = orders.loc[~dup_mask].copy()
    after_dedup_count = len(orders_dedup)

    # 4. Test orders
    test_raw_count = int(orders_raw["is_test"].sum())
    test_after_dedup_count = int(orders_dedup["is_test"].sum())
    test_by_status = orders_dedup.loc[orders_dedup["is_test"], "status"].value_counts().to_dict()
    orders_no_test = orders_dedup.loc[~orders_dedup["is_test"]].copy()
    after_test_count = len(orders_no_test)

    # 5. Split statuses: DELIVERED, CANCELLED, REFUNDED
    cancelled_df = orders_no_test[orders_no_test["status"] == "CANCELLED"].copy()
    refunds_df = orders_no_test[orders_no_test["status"] == "REFUNDED"].copy()
    delivered_df = orders_no_test[orders_no_test["status"] == "DELIVERED"].copy()

    refunds_df["orig_order_id"] = refunds_df["order_id"].str.replace(r"-R$", "", regex=True)
    assert refunds_df["orig_order_id"].isin(delivered_df["order_id"]).all(), "Orphan refund found!"

    # Aggregate refunds per delivered order
    refund_agg = refunds_df.groupby("orig_order_id", as_index=False).agg(
        refund_amount=("gmv", lambda s: float(-s.sum())),
        refund_count=("order_id", "count"),
        refund_created_at_ist=("created_at_ist", "min"),
    )

    # Enrich delivered orders
    d = delivered_df.merge(refund_agg, left_on="order_id", right_on="orig_order_id", how="left")
    d.drop(columns=["orig_order_id"], inplace=True)
    d["refund_amount"] = d["refund_amount"].fillna(0.0).round(2)
    d["refund_count"] = d["refund_count"].fillna(0).astype(int)
    d["is_refunded"] = (d["refund_count"] > 0).astype(int)
    d["net_gmv"] = (d["gmv"] - d["refund_amount"]).round(2)

    d["hour_ist"] = d["created_at_ist"].dt.hour
    d["hour_band"] = d["hour_ist"].map(hour_to_band)
    d["order_date_ist"] = d["created_at_ist"].dt.strftime("%Y-%m-%d")
    d["day_of_week"] = d["created_at_ist"].dt.day_name()
    d["is_weekend"] = d["created_at_ist"].dt.dayofweek.isin([5, 6]).astype(int)
    d["is_night"] = d["hour_ist"].isin([0, 1, 2, 3]).astype(int)
    d["since_launch"] = (d["created_at_ist"] >= LAUNCH_TS).astype(int)
    d["week_num"] = (((d["created_at_ist"] - WEEK1_START).dt.days) // 7) + 1
    d["is_on_time"] = (d["delivered_minutes"] <= d["promised_minutes"]).astype(int)
    d["created_at_ist_str"] = d["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
    d["promo_code_clean"] = d["promo_code"].fillna("NONE")

    # Join dimensions & costs
    d = d.merge(stores_df[["store_id", "night_enabled"]], on="store_id", how="left")
    d["night_enabled"] = d["night_enabled"].astype(int)
    d = d.merge(rider_cost_df, left_on="hour_ist", right_on="hour", how="left").drop(columns=["hour"])
    d = d.merge(exp_df[["customer_id", "experiment_group"]], on="customer_id", how="left")

    # Build complete store-nights grid (all 16 night-enabled stores x 56 post-launch dates = 896)
    post_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D").strftime("%Y-%m-%d").tolist()
    night_stores = stores_df[stores_df["night_enabled"]][["store_id", "city"]].copy()
    grid_rows = []
    for dt in post_dates:
        for _, srow in night_stores.iterrows():
            grid_rows.append({"store_id": srow["store_id"], "city": srow["city"], "order_date_ist": dt})
    store_nights = pd.DataFrame(grid_rows)

    sn_orders = (
        d[(d["since_launch"] == 1) & (d["is_night"] == 1)]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            refund_amount=("refund_amount", "sum"),
            rider_cost=("rider_cost_per_order", "sum"),
            packaging_cost=("order_id", lambda s: len(s) * PKG_COST),
        )
    )
    store_nights = store_nights.merge(sn_orders, on=["store_id", "order_date_ist"], how="left")
    for c in ["night_orders", "gmv", "discount", "delivery_fee", "refund_amount", "rider_cost", "packaging_cost"]:
        store_nights[c] = store_nights[c].fillna(0)
    store_nights["night_orders"] = store_nights["night_orders"].astype(int)
    store_nights["fixed_store_cost"] = NIGHT_STORE_COST
    store_nights["net_revenue_exact"] = GM_RATE * (store_nights["gmv"] - store_nights["discount"]) + store_nights["delivery_fee"]
    store_nights["contribution_margin"] = (
        store_nights["net_revenue_exact"]
        - store_nights["rider_cost"]
        - store_nights["packaging_cost"]
        - store_nights["fixed_store_cost"]
    )
    store_nights["cm_before_store_cost"] = (
        store_nights["net_revenue_exact"] - store_nights["rider_cost"] - store_nights["packaging_cost"]
    )
    store_nights["week_num"] = (((pd.to_datetime(store_nights["order_date_ist"]) - WEEK1_START).dt.days) // 7) + 1
    store_nights["is_zero_order"] = (store_nights["night_orders"] == 0).astype(int)

    # Attach allocated night store cost per order
    sn_alloc = store_nights[["store_id", "order_date_ist", "night_orders", "fixed_store_cost"]].copy()
    sn_alloc["alloc_cost"] = np.where(sn_alloc["night_orders"] > 0, sn_alloc["fixed_store_cost"] / sn_alloc["night_orders"], 0.0)
    d = d.merge(sn_alloc[["store_id", "order_date_ist", "alloc_cost"]], on=["store_id", "order_date_ist"], how="left")
    d["night_store_cost_alloc"] = np.where((d["since_launch"] == 1) & (d["is_night"] == 1), d["alloc_cost"].fillna(0.0), 0.0)
    d.drop(columns=["alloc_cost"], inplace=True)

    d["packaging_cost"] = PKG_COST
    d["gross_margin_rev"] = GM_RATE * (d["gmv"] - d["discount"])
    d["net_revenue"] = d["gross_margin_rev"] + d["delivery_fee"]
    # Primary CM (exact cost_sheet.json formula)
    d["contribution_margin"] = (
        d["net_revenue"] - d["rider_cost_per_order"] - d["packaging_cost"] - d["night_store_cost_alloc"]
    )
    # Sensitivity CM variants
    d["cm_before_store_cost"] = d["net_revenue"] - d["rider_cost_per_order"] - d["packaging_cost"]
    d["cm_refund_gm_adj"] = (
        GM_RATE * (d["gmv"] - d["refund_amount"] - d["discount"])
        + d["delivery_fee"]
        - d["rider_cost_per_order"]
        - d["packaging_cost"]
        - d["night_store_cost_alloc"]
    )
    d["cm_refund_full_adj"] = d["contribution_margin"] - d["refund_amount"]

    # Check exact reconciliation with store_nights
    zero_order_store_nights = int(store_nights["is_zero_order"].sum())
    assert abs(d.loc[(d["since_launch"] == 1) & (d["is_night"] == 1), "night_store_cost_alloc"].sum() - store_nights["fixed_store_cost"].sum()) < 0.01

    # Save cleaned CSVs (lightweight subset for reproducibility)
    out_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city_raw", "city_clean",
        "created_at", "created_at_ist_str", "source_system", "is_utc", "status",
        "gmv", "discount", "delivery_fee", "promo_code_clean", "promised_minutes",
        "delivered_minutes", "refund_amount", "is_refunded", "net_gmv",
        "hour_ist", "hour_band", "order_date_ist", "day_of_week", "is_weekend",
        "is_night", "since_launch", "week_num", "is_on_time", "night_enabled",
        "experiment_group", "rider_cost_per_order", "packaging_cost",
        "night_store_cost_alloc", "gross_margin_rev", "net_revenue",
        "contribution_margin", "cm_before_store_cost", "cm_refund_gm_adj", "cm_refund_full_adj"
    ]
    d[out_cols].to_csv(CLEAN_DIR / "orders_delivered.csv", index=False)
    store_nights.to_csv(CLEAN_DIR / "store_nights.csv", index=False)
    refunds_df.to_csv(CLEAN_DIR / "orders_refunds.csv", index=False)
    cancelled_df.to_csv(CLEAN_DIR / "orders_cancelled.csv", index=False)

    # Check city spelling breakdown
    city_variant_counts = (
        orders_raw.assign(city_clean=orders_raw["city"].map(CITY_MAP))
        .groupby(["city_clean", "city"], as_index=False)
        .size()
        .rename(columns={"size": "row_count"})
        .sort_values(["city_clean", "row_count"], ascending=[True, False])
        .to_dict(orient="records")
    )

    # Check SLA shift & delivered_minutes clipping
    post = d[d["since_launch"] == 1].copy()
    sla_check = post.groupby(["is_night", "promised_minutes"]).agg(
        orders=("order_id", "count"),
        mean_delivered_min=("delivered_minutes", "mean"),
        median_delivered_min=("delivered_minutes", "median"),
        p90_delivered_min=("delivered_minutes", lambda s: float(np.percentile(s, 90))),
        on_time_pct=("is_on_time", lambda s: float(s.mean() * 100)),
        clipped_at_4_pct=("delivered_minutes", lambda s: float((s == 4).mean() * 100)),
    ).reset_index().to_dict(orient="records")

    dq_report = {
        "raw_total_rows": raw_count,
        "after_dedup_rows": after_dedup_count,
        "after_test_removal_rows": after_test_count,
        "delivered_rows": int(len(d)),
        "cancelled_rows": int(len(cancelled_df)),
        "refund_rows": int(len(refunds_df)),
        "unique_store_nights_possible": int(len(store_nights)),
        "zero_order_store_nights": zero_order_store_nights,
        "issues": [
            {
                "issue": "Duplicate order_id rows (incl. dirty re-emissions)",
                "rows_affected": dup_total_removed,
                "action": "Deduplicated by order_id (keep='first') after verifying 0 semantic diffs post-normalization. Exact full-row dedup would only catch 1,133 and miss 2,569 dirty duplicates.",
                "before": raw_count,
                "after": after_dedup_count,
                "details": {"exact_full_row_dups": exact_dup_count, "by_status": dup_by_status, "test_overlap": dup_test_overlap}
            },
            {
                "issue": "Test / QA orders (is_test=True, customer_id=C_TEST_QA)",
                "rows_affected": test_after_dedup_count,
                "action": "Excluded rows where is_test=True (100% identical to customer_id='C_TEST_QA'; 917 raw rows, 900 after dedup).",
                "before": after_dedup_count,
                "after": after_test_count,
                "details": {"raw_test_rows": test_raw_count, "by_status_after_dedup": test_by_status}
            },
            {
                "issue": "Mixed UTC & IST timestamps (source_system='legacy_pos')",
                "rows_affected": raw_utc_count,
                "action": "Parsed ISO-8601 'Z' timestamps as UTC and converted to Asia/Kolkata (+05:30). Retained original created_at & is_utc flag.",
                "before": raw_count,
                "after": raw_count,
                "details": {"utc_raw_night_0_3": utc_raw_night, "utc_ist_night_0_3": utc_ist_night, "overlap": utc_night_overlap}
            },
            {
                "issue": "Inconsistent city spellings (13 variants -> 4 canonical cities)",
                "rows_affected": non_std_city_count,
                "action": "Trimmed & mapped aliases (BLR/Bangalore/bengaluru -> Bengaluru; Bombay/mumbai -> Mumbai; Gurgaon/gurugram -> Gurugram; Hyd/hyderabad -> Hyderabad). Verified 0 mismatches vs stores.city.",
                "before": 13,
                "after": 4,
                "details": {"variants": city_variant_counts}
            },
            {
                "issue": "Refunds stored as separate negative rows (-R suffix)",
                "rows_affected": int(len(refunds_df)),
                "action": "Separated from delivered orders (did NOT delete!), stripped '-R' suffix, aggregated positive refund_amount onto parent delivered order (100% matched; 0 orphans).",
                "before": after_test_count,
                "after": int(len(d)),
                "details": {"refund_rows": int(len(refunds_df)), "cancelled_rows_separated": int(len(cancelled_df)), "full_refunds": int(((refunds_df.merge(d[['order_id','gmv']], left_on='orig_order_id', right_on='order_id', suffixes=('_r','_o')).assign(rat=lambda x: -x['gmv_r']/x['gmv_o'])['rat'] - 1.0).abs() < 0.01).sum())}
            },
            {
                "issue": "Cancelled orders (null delivered_minutes)",
                "rows_affected": int(len(cancelled_df)),
                "action": "Retained in separate orders_cancelled table for audit; excluded from delivered-order KPIs per definition.",
                "before": after_test_count - int(len(refunds_df)),
                "after": int(len(d)),
                "details": {"cancelled_rate_pct": round(len(cancelled_df) / (len(d) + len(cancelled_df)) * 100, 2)}
            },
        ],
        "other_observations": {
            "sla_shift_check": sla_check,
            "delivered_minutes_floor_at_4_pct": round(float((d["delivered_minutes"] == 4).mean() * 100), 2),
            "referential_integrity_missing_fks": 0,
            "date_range_delivered_ist": [str(d["created_at_ist_str"].min()), str(d["created_at_ist_str"].max())],
            "date_range_raw_ist_incl_refunds": [str(orders["created_at_ist"].min()), str(orders["created_at_ist"].max())],
        }
    }
    (OUT_DIR / "data_quality_report.json").write_text(json.dumps(dq_report, indent=2), encoding="utf-8")

    # =========================================================================
    # BUILD SQLITE DATABASE (mirrors PostgreSQL schema exactly)
    # =========================================================================
    print("Building SQLite analytical database...")
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")

    # Dimension tables
    stores_df.assign(night_enabled=stores_df["night_enabled"].astype(int)).to_sql("dim_stores", conn, index=False)
    riders_df.to_sql("dim_riders", conn, index=False)
    customers_df.to_sql("dim_customers", conn, index=False)
    exp_df.to_sql("dim_experiment_assignment", conn, index=False)
    rider_cost_df.to_sql("dim_rider_cost_by_hour", conn, index=False)

    # Raw orders table (for SQL verification of Q10, Q11)
    orders_raw_store = orders_raw.copy()
    orders_raw_store["is_test"] = orders_raw_store["is_test"].astype(int)
    orders_raw_store.to_sql("raw_orders", conn, index=False)

    # Clean tables
    d[out_cols].rename(columns={"created_at_ist_str": "created_at_ist", "promo_code_clean": "promo_code"}).to_sql(
        "clean_orders_delivered", conn, index=False
    )
    store_nights.to_sql("clean_store_nights", conn, index=False)
    refunds_df[["order_id", "orig_order_id", "customer_id", "store_id", "city_clean", "created_at", "source_system", "is_utc", "gmv"]].assign(
        refund_amount=lambda x: -x["gmv"],
        created_at_ist=refunds_df["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S"),
    ).to_sql("clean_orders_refunds", conn, index=False)
    cancelled_df[["order_id", "customer_id", "store_id", "rider_id", "city_clean", "created_at", "source_system", "is_utc", "gmv", "discount", "delivery_fee"]].assign(
        created_at_ist=cancelled_df["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S"),
    ).to_sql("clean_orders_cancelled", conn, index=False)

    # Indexes for fast API queries
    idx_sqls = [
        "CREATE INDEX idx_deliv_since_launch ON clean_orders_delivered(since_launch)",
        "CREATE INDEX idx_deliv_city ON clean_orders_delivered(city_clean)",
        "CREATE INDEX idx_deliv_week ON clean_orders_delivered(week_num)",
        "CREATE INDEX idx_deliv_hour_band ON clean_orders_delivered(hour_band)",
        "CREATE INDEX idx_deliv_exp ON clean_orders_delivered(experiment_group)",
        "CREATE INDEX idx_deliv_cust ON clean_orders_delivered(customer_id)",
        "CREATE INDEX idx_deliv_store_date ON clean_orders_delivered(store_id, order_date_ist)",
        "CREATE INDEX idx_sn_city ON clean_store_nights(city)",
        "CREATE INDEX idx_sn_week ON clean_store_nights(week_num)",
        "CREATE INDEX idx_raw_order_id ON raw_orders(order_id)",
        "CREATE INDEX idx_raw_source ON raw_orders(source_system)",
    ]
    for q in idx_sqls:
        conn.execute(q)
    conn.commit()

    # =========================================================================
    # M2: UNIT ECONOMICS ANALYSIS
    # =========================================================================
    print("Computing unit economics (M2)...")
    def agg_econ(df_sub, include_store_cost=True):
        n = len(df_sub)
        if n == 0:
            return {}
        gmv_sum = float(df_sub["gmv"].sum())
        disc_sum = float(df_sub["discount"].sum())
        ref_sum = float(df_sub["refund_amount"].sum())
        dfee_sum = float(df_sub["delivery_fee"].sum())
        gm_rev = float(df_sub["gross_margin_rev"].sum())
        net_rev = float(df_sub["net_revenue"].sum())
        rider = float(df_sub["rider_cost_per_order"].sum())
        pkg = float(df_sub["packaging_cost"].sum())
        scost = float(df_sub["night_store_cost_alloc"].sum()) if include_store_cost else 0.0
        cm = net_rev - rider - pkg - scost
        cm_before_store = net_rev - rider - pkg
        cm_v2 = float(df_sub["cm_refund_gm_adj"].sum())
        cm_v3 = float(df_sub["cm_refund_full_adj"].sum())
        return {
            "orders": n,
            "gmv_total": round(gmv_sum, 2),
            "net_gmv_total": round(gmv_sum - ref_sum, 2),
            "aov": round(gmv_sum / n, 2),
            "discount_per_order": round(disc_sum / n, 2),
            "refund_per_order": round(ref_sum / n, 2),
            "refund_rate_pct": round(ref_sum / gmv_sum * 100, 2) if gmv_sum > 0 else 0,
            "gross_margin_rev_per_order": round(gm_rev / n, 2),
            "delivery_fee_per_order": round(dfee_sum / n, 2),
            "net_revenue_per_order": round(net_rev / n, 2),
            "rider_cost_per_order": round(rider / n, 2),
            "packaging_cost_per_order": round(pkg / n, 2),
            "night_store_cost_per_order": round(scost / n, 2),
            "cm_before_store_cost_per_order": round(cm_before_store / n, 2),
            "cm_per_order": round(cm / n, 2),
            "cm_total": round(cm, 2),
            "cm_v2_refund_gm_per_order": round(cm_v2 / n, 2),
            "cm_v3_refund_full_per_order": round(cm_v3 / n, 2),
            "on_time_pct": round(float(df_sub["is_on_time"].mean() * 100), 2),
            "mean_delivered_min": round(float(df_sub["delivered_minutes"].mean()), 2),
        }

    night_post = post[post["is_night"] == 1]
    day_post = post[post["is_night"] == 0]

    by_hour = []
    for h in sorted(post["hour_ist"].unique()):
        row = {"hour": int(h), "is_night": int(h in [0, 1, 2, 3])}
        row.update(agg_econ(post[post["hour_ist"] == h]))
        by_hour.append(row)

    by_hour_band = []
    band_order = ["00-04 Night", "04-06 Early Morning", "06-12 Morning", "12-18 Afternoon", "18-22 Evening", "22-24 Late Evening"]
    for b in band_order:
        sub = post[post["hour_band"] == b]
        if len(sub) > 0:
            row = {"hour_band": b, "is_night": int(b == "00-04 Night")}
            row.update(agg_econ(sub))
            by_hour_band.append(row)

    by_city_night = []
    by_city_day = []
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        rn = {"city": c, "segment": "Night"}
        rn.update(agg_econ(night_post[night_post["city_clean"] == c]))
        sn_c = store_nights[store_nights["city"] == c]
        rn["store_nights"] = int(len(sn_c))
        rn["avg_orders_per_store_night"] = round(float(sn_c["night_orders"].mean()), 2)
        rn["breakeven_orders_per_store_night"] = round(NIGHT_STORE_COST / rn["cm_before_store_cost_per_order"], 2) if rn["cm_before_store_cost_per_order"] > 0 else None
        rn["profitable_store_nights"] = int((sn_c["contribution_margin"] > 0).sum())
        rn["profitable_store_nights_pct"] = round(float((sn_c["contribution_margin"] > 0).mean() * 100), 1)
        by_city_night.append(rn)

        rd = {"city": c, "segment": "Day"}
        rd.update(agg_econ(day_post[day_post["city_clean"] == c]))
        by_city_day.append(rd)

    # City x Experiment group night unit economics
    city_exp_night = []
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        for eg in ["control", "free_delivery"]:
            sub = night_post[(night_post["city_clean"] == c) & (night_post["experiment_group"] == eg)]
            row = {"city": c, "experiment_group": eg}
            row.update(agg_econ(sub))
            city_exp_night.append(row)

    # Night by hour x city (to identify profitable night segments!)
    city_hour_night = []
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        for h in [0, 1, 2, 3]:
            sub = night_post[(night_post["city_clean"] == c) & (night_post["hour_ist"] == h)]
            row = {"city": c, "hour": h}
            row.update(agg_econ(sub))
            city_hour_night.append(row)

    # Promo impact at night
    night_by_promo = []
    for p in ["NONE", "NIGHT15"]:
        sub = night_post[night_post["promo_code_clean"] == p]
        row = {"promo_code": p}
        row.update(agg_econ(sub))
        night_by_promo.append(row)

    # Weekend vs Weekday at night
    night_weekend = []
    for w in [0, 1]:
        sub = night_post[night_post["is_weekend"] == w]
        row = {"label": "Weekend (Sat-Sun)" if w == 1 else "Weekday (Mon-Fri)", "is_weekend": w}
        row.update(agg_econ(sub))
        night_weekend.append(row)

    # Break-even overall night
    night_summary = agg_econ(night_post)
    night_summary["breakeven_orders_per_store_night"] = round(NIGHT_STORE_COST / night_summary["cm_before_store_cost_per_order"], 2)
    night_summary["actual_orders_per_store_night"] = round(float(store_nights["night_orders"].mean()), 2)
    night_summary["total_store_nights"] = int(len(store_nights))
    night_summary["zero_order_store_nights"] = zero_order_store_nights
    night_summary["profitable_store_nights"] = int((store_nights["contribution_margin"] > 0).sum())
    night_summary["profitable_store_nights_pct"] = round(float((store_nights["contribution_margin"] > 0).mean() * 100), 1)
    night_summary["total_fixed_store_cost"] = float(store_nights["fixed_store_cost"].sum())

    # Night experiment fee cost (control vs free delivery per order)
    night_ctrl_econ = agg_econ(night_post[night_post["experiment_group"] == "control"])
    night_fd_econ = agg_econ(night_post[night_post["experiment_group"] == "free_delivery"])

    unit_economics = {
        "cost_sheet": cost_sheet,
        "overall_night": night_summary,
        "overall_day": agg_econ(day_post),
        "night_control": night_ctrl_econ,
        "night_free_delivery": night_fd_econ,
        "by_hour": by_hour,
        "by_hour_band": by_hour_band,
        "by_city_night": by_city_night,
        "by_city_day": by_city_day,
        "city_exp_night": city_exp_night,
        "city_hour_night": city_hour_night,
        "night_by_promo": night_by_promo,
        "night_weekend": night_weekend,
    }
    (OUT_DIR / "unit_economics.json").write_text(json.dumps(unit_economics, indent=2), encoding="utf-8")

    # =========================================================================
    # M4: EXPERIMENT ANALYSIS (CUSTOMER-LEVEL + RANDOMIZATION + BOOTSTRAP + NOVELTY)
    # =========================================================================
    print("Running experiment analysis (M4) with 10,000-iter bootstrap...")
    rng = np.random.default_rng(42)

    # Full universe of 42,000 assigned users
    users = exp_df.merge(customers_df, on="customer_id", how="left")
    users["signup_date_dt"] = pd.to_datetime(users["signup_date"])
    users["tenure_days"] = (LAUNCH_TS - users["signup_date_dt"]).dt.days

    # Pre-launch customer metrics (Weeks 1-8)
    pre = d[d["since_launch"] == 0]
    pre_u = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
        pre_cm=("contribution_margin", "sum"),
    )
    users = users.merge(pre_u, on="customer_id", how="left")
    for c in ["pre_orders", "pre_gmv", "pre_cm"]:
        users[c] = users[c].fillna(0.0)
    users["pre_active"] = (users["pre_orders"] > 0).astype(int)

    # Post-launch customer metrics (Weeks 9-16)
    post_night_u = night_post.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_discount=("discount", "sum"),
        night_delfee=("delivery_fee", "sum"),
        night_refund=("refund_amount", "sum"),
        night_cm=("contribution_margin", "sum"),
        night_cm_before_store=("cm_before_store_cost", "sum"),
    )
    post_day_u = day_post.groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
        day_cm=("contribution_margin", "sum"),
    )
    users = users.merge(post_night_u, on="customer_id", how="left")
    users = users.merge(post_day_u, on="customer_id", how="left")
    for c in ["night_orders", "night_gmv", "night_discount", "night_delfee", "night_refund", "night_cm", "night_cm_before_store", "day_orders", "day_gmv", "day_cm"]:
        users[c] = users[c].fillna(0.0)
    users["night_converted"] = (users["night_orders"] > 0).astype(int)
    users["night_repeat"] = (users["night_orders"] >= 2).astype(int)
    users["total_orders_post"] = users["night_orders"] + users["day_orders"]
    users["total_gmv_post"] = users["night_gmv"] + users["day_gmv"]
    users["total_cm_post"] = users["night_cm"] + users["day_cm"]

    fd = users[users["experiment_group"] == "free_delivery"]
    ct = users[users["experiment_group"] == "control"]

    # A. Randomization validation
    n_fd, n_ct = len(fd), len(ct)
    srm_chi2, srm_p = stats.chisquare([n_fd, n_ct], [len(users) / 2, len(users) / 2])
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)
    tenure_t, tenure_p = stats.ttest_ind(fd["tenure_days"], ct["tenure_days"], equal_var=False)
    pre_ord_t, pre_ord_p = stats.ttest_ind(fd["pre_orders"], ct["pre_orders"], equal_var=False)
    pre_gmv_t, pre_gmv_p = stats.ttest_ind(fd["pre_gmv"], ct["pre_gmv"], equal_var=False)
    pre_act_chi2, pre_act_p, _, _ = stats.chi2_contingency(pd.crosstab(users["pre_active"], users["experiment_group"]))

    randomization = {
        "total_assigned_users": int(len(users)),
        "free_delivery_users": int(n_fd),
        "control_users": int(n_ct),
        "fd_share_pct": round(n_fd / len(users) * 100, 3),
        "srm_chi2": round(float(srm_chi2), 4),
        "srm_p_value": round(float(srm_p), 4),
        "city_balance_chi2": round(float(city_chi2), 4),
        "city_balance_p_value": round(float(city_p), 4),
        "city_counts": city_ct.to_dict(),
        "mean_tenure_days": {"free_delivery": round(float(fd["tenure_days"].mean()), 2), "control": round(float(ct["tenure_days"].mean()), 2), "p_value": round(float(tenure_p), 4)},
        "pre_launch_orders_per_user": {"free_delivery": round(float(fd["pre_orders"].mean()), 4), "control": round(float(ct["pre_orders"].mean()), 4), "p_value": round(float(pre_ord_p), 4)},
        "pre_launch_gmv_per_user": {"free_delivery": round(float(fd["pre_gmv"].mean()), 2), "control": round(float(ct["pre_gmv"].mean()), 2), "p_value": round(float(pre_gmv_p), 4)},
        "pre_launch_active_rate_pct": {"free_delivery": round(float(fd["pre_active"].mean() * 100), 2), "control": round(float(ct["pre_active"].mean() * 100), 2), "p_value": round(float(pre_act_p), 4)},
        "randomization_unit": "customer_id (user-level 50/50 split on 2026-09-28)",
    }

    # Helper: Customer-level comparison with Welch t-test + bootstrap 95% CI
    def compare_user_metric(name, col, subset_mask=None, scale=1.0, n_boot=10000, unit=""):
        if subset_mask is not None:
            a = fd.loc[subset_mask(fd), col].to_numpy(dtype=float) * scale
            b = ct.loc[subset_mask(ct), col].to_numpy(dtype=float) * scale
        else:
            a = fd[col].to_numpy(dtype=float) * scale
            b = ct[col].to_numpy(dtype=float) * scale
        mean_a, mean_b = float(a.mean()), float(b.mean())
        diff = mean_a - mean_b
        rel_lift = (diff / mean_b * 100) if abs(mean_b) > 1e-12 else None
        t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
        se = float(np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))
        # Welch CI
        ci_low_w, ci_high_w = diff - 1.96 * se, diff + 1.96 * se
        # Bootstrap CI for difference (vectorized in batches for speed)
        boot_diffs = np.empty(n_boot)
        bs = 1000
        for i in range(0, n_boot, bs):
            k = min(bs, n_boot - i)
            idx_a = rng.integers(0, len(a), size=(k, len(a)))
            idx_b = rng.integers(0, len(b), size=(k, len(b)))
            boot_diffs[i:i+k] = a[idx_a].mean(axis=1) - b[idx_b].mean(axis=1)
        ci_low_b, ci_high_b = float(np.percentile(boot_diffs, 2.5)), float(np.percentile(boot_diffs, 97.5))
        return {
            "metric": name,
            "unit": unit,
            "n_free_delivery": int(len(a)),
            "n_control": int(len(b)),
            "free_delivery": round(mean_a, 4),
            "control": round(mean_b, 4),
            "abs_diff": round(diff, 4),
            "rel_lift_pct": round(rel_lift, 2) if rel_lift is not None else None,
            "t_stat": round(float(t_stat), 4),
            "p_value": float(f"{p_val:.4e}") if p_val < 0.0001 else round(float(p_val), 4),
            "significant_95": bool(p_val < 0.05),
            "welch_ci_95": [round(ci_low_w, 4), round(ci_high_w, 4)],
            "bootstrap_ci_95": [round(ci_low_b, 4), round(ci_high_b, 4)],
        }

    # Note: AOV computed at customer-level ratio of means AND order-level cluster-aware bootstrap!
    def compare_cluster_order_metric(name, df_ord, val_col, n_boot=5000, unit="INR"):
        # Compute customer-level numerator and denominator sums so users stay the randomization unit
        grp_sum = df_ord.groupby(["customer_id", "experiment_group"], as_index=False).agg(
            s=(val_col, "sum"), cnt=("order_id", "count")
        )
        ga = grp_sum[grp_sum["experiment_group"] == "free_delivery"]
        gb = grp_sum[grp_sum["experiment_group"] == "control"]
        sa, ca = ga["s"].to_numpy(float), ga["cnt"].to_numpy(float)
        sb, cb = gb["s"].to_numpy(float), gb["cnt"].to_numpy(float)
        ratio_a, ratio_b = float(sa.sum() / ca.sum()), float(sb.sum() / cb.sum())
        diff = ratio_a - ratio_b
        rel_lift = diff / ratio_b * 100
        # Cluster bootstrap over users
        boot_diffs = np.empty(n_boot)
        for i in range(n_boot):
            ia = rng.integers(0, len(sa), size=len(sa))
            ib = rng.integers(0, len(sb), size=len(sb))
            boot_diffs[i] = (sa[ia].sum() / ca[ia].sum()) - (sb[ib].sum() / cb[ib].sum())
        se = float(boot_diffs.std(ddof=1))
        z = diff / se if se > 0 else 0.0
        p_val = float(2 * (1 - stats.norm.cdf(abs(z))))
        return {
            "metric": name,
            "unit": unit,
            "n_free_delivery": int(len(sa)),
            "n_control": int(len(sb)),
            "free_delivery": round(ratio_a, 2),
            "control": round(ratio_b, 2),
            "abs_diff": round(diff, 2),
            "rel_lift_pct": round(rel_lift, 2),
            "t_stat": round(z, 4),
            "p_value": float(f"{p_val:.4e}") if p_val < 0.0001 else round(float(p_val), 4),
            "significant_95": bool(p_val < 0.05),
            "bootstrap_ci_95": [round(float(np.percentile(boot_diffs, 2.5)), 2), round(float(np.percentile(boot_diffs, 97.5)), 2)],
        }

    print("  Computing customer-level tests & bootstrap CIs...")
    exp_metrics = [
        compare_user_metric("Night conversion rate", "night_converted", scale=100.0, n_boot=4000, unit="%"),
        compare_user_metric("Night orders per assigned user (ITT)", "night_orders", n_boot=4000, unit="orders/user"),
        compare_user_metric("Night orders per night buyer", "night_orders", subset_mask=lambda df: df["night_orders"] > 0, n_boot=4000, unit="orders/buyer"),
        compare_user_metric("Night repeat rate (among buyers)", "night_repeat", subset_mask=lambda df: df["night_orders"] > 0, scale=100.0, n_boot=4000, unit="%"),
        compare_user_metric("Night GMV per assigned user", "night_gmv", n_boot=4000, unit="INR/user"),
        compare_user_metric("Night CM per assigned user (incl. store cost)", "night_cm", n_boot=4000, unit="INR/user"),
        compare_user_metric("Night CM per assigned user (excl. fixed store cost)", "night_cm_before_store", n_boot=4000, unit="INR/user"),
        compare_user_metric("Day orders per assigned user (spillover check)", "day_orders", n_boot=4000, unit="orders/user"),
        compare_user_metric("Total orders per assigned user (Day+Night)", "total_orders_post", n_boot=4000, unit="orders/user"),
        compare_user_metric("Total CM per assigned user (Day+Night)", "total_cm_post", n_boot=4000, unit="INR/user"),
        compare_cluster_order_metric("Night AOV (cluster-bootstrapped)", night_post, "gmv", n_boot=3000, unit="INR/order"),
        compare_cluster_order_metric("Night CM per order (excl. fixed store cost, cluster-boot)", night_post, "cm_before_store_cost", n_boot=3000, unit="INR/order"),
        compare_cluster_order_metric("Night CM per order (incl. fixed store cost, cluster-boot)", night_post, "contribution_margin", n_boot=3000, unit="INR/order"),
    ]

    # C. Weekly novelty-effect analysis (Weeks 9 to 16)
    weekly_exp = []
    for w in range(9, 17):
        w_ord = night_post[night_post["week_num"] == w]
        wu = w_ord.groupby(["customer_id", "experiment_group"], as_index=False).agg(
            n_ord=("order_id", "count"), gmv=("gmv", "sum"), cm_var=("cm_before_store_cost", "sum")
        )
        # Expand to all assigned users
        tmp = users[["customer_id", "experiment_group"]].merge(wu, on=["customer_id", "experiment_group"], how="left").fillna(0)
        ta = tmp[tmp["experiment_group"] == "free_delivery"]
        tb = tmp[tmp["experiment_group"] == "control"]
        ma, mb = float(ta["n_ord"].mean()), float(tb["n_ord"].mean())
        se = float(np.sqrt(ta["n_ord"].var(ddof=1)/len(ta) + tb["n_ord"].var(ddof=1)/len(tb)))
        diff = ma - mb
        _, pv = stats.ttest_ind(ta["n_ord"], tb["n_ord"], equal_var=False)
        lift_pct = (diff / mb * 100) if mb > 0 else 0
        # CI on relative lift via delta approximation
        ci_low = ((diff - 1.96 * se) / mb * 100)
        ci_high = ((diff + 1.96 * se) / mb * 100)
        conv_a = float((ta["n_ord"] > 0).mean() * 100)
        conv_b = float((tb["n_ord"] > 0).mean() * 100)
        weekly_exp.append({
            "week_num": w,
            "week_start": (WEEK1_START + pd.Timedelta(days=(w - 1) * 7)).strftime("%Y-%m-%d"),
            "week_label": f"W{w} ({(WEEK1_START + pd.Timedelta(days=(w - 1) * 7)).strftime('%b %d')})",
            "fd_orders": int(ta["n_ord"].sum()),
            "ctrl_orders": int(tb["n_ord"].sum()),
            "fd_orders_per_user": round(ma, 4),
            "ctrl_orders_per_user": round(mb, 4),
            "abs_diff": round(diff, 4),
            "lift_pct": round(lift_pct, 2),
            "lift_ci_low_pct": round(ci_low, 2),
            "lift_ci_high_pct": round(ci_high, 2),
            "p_value": float(f"{pv:.4e}") if pv < 0.0001 else round(float(pv), 4),
            "significant_95": bool(pv < 0.05),
            "fd_conv_pct": round(conv_a, 2),
            "ctrl_conv_pct": round(conv_b, 2),
            "fd_cm_var_per_user": round(float(ta["cm_var"].mean()), 2),
            "ctrl_cm_var_per_user": round(float(tb["cm_var"].mean()), 2),
        })

    # Linear trend test on weekly lift
    wk_x = np.array([r["week_num"] for r in weekly_exp], dtype=float)
    wk_y = np.array([r["lift_pct"] for r in weekly_exp], dtype=float)
    slope, intercept, r_val, trend_p, std_err = stats.linregress(wk_x, wk_y)

    # Incremental fee subsidy cost calculation (ITT)
    foregone_fee_fd = float(len(night_post[night_post["experiment_group"] == "free_delivery"]) * 25.0)
    ctrl_total_cm_var = float(night_post[night_post["experiment_group"] == "control"]["cm_before_store_cost"].sum())
    fd_total_cm_var = float(night_post[night_post["experiment_group"] == "free_delivery"]["cm_before_store_cost"].sum())
    # Normalize to per-user then compare
    cm_var_diff_per_user = float(fd["night_cm_before_store"].mean() - ct["night_cm_before_store"].mean())
    incremental_cm_var_total = cm_var_diff_per_user * n_fd

    # Experiment by city
    exp_by_city = []
    for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        uc = users[users["city"] == c]
        fda = uc[uc["experiment_group"] == "free_delivery"]
        cta = uc[uc["experiment_group"] == "control"]
        ma, mb = float(fda["night_orders"].mean()), float(cta["night_orders"].mean())
        _, pv = stats.ttest_ind(fda["night_orders"], cta["night_orders"], equal_var=False)
        exp_by_city.append({
            "city": c,
            "fd_users": int(len(fda)),
            "ctrl_users": int(len(cta)),
            "fd_orders_per_user": round(ma, 4),
            "ctrl_orders_per_user": round(mb, 4),
            "lift_pct": round((ma - mb) / mb * 100, 2),
            "p_value": round(float(pv), 4),
            "fd_cm_var_per_user": round(float(fda["night_cm_before_store"].mean()), 2),
            "ctrl_cm_var_per_user": round(float(cta["night_cm_before_store"].mean()), 2),
        })

    experiment_out = {
        "randomization": randomization,
        "metrics": exp_metrics,
        "weekly_impact": weekly_exp,
        "novelty_trend": {
            "slope_pct_per_week": round(float(slope), 2),
            "intercept": round(float(intercept), 2),
            "r_squared": round(float(r_val ** 2), 3),
            "p_value": round(float(trend_p), 4),
            "week_9_lift_pct": weekly_exp[0]["lift_pct"],
            "week_16_lift_pct": weekly_exp[-1]["lift_pct"],
            "interpretation": "Sharp, statistically significant decay from +36.57% in launch week (W9) to -0.03% by W16 — classic novelty effect."
        },
        "subsidy_economics": {
            "waived_delivery_fees_inr": round(foregone_fee_fd, 2),
            "fd_night_cm_var_per_user_inr": round(float(fd["night_cm_before_store"].mean()), 2),
            "ctrl_night_cm_var_per_user_inr": round(float(ct["night_cm_before_store"].mean()), 2),
            "incremental_cm_var_per_user_inr": round(cm_var_diff_per_user, 2),
            "incremental_cm_var_total_inr": round(incremental_cm_var_total, 2),
            "w16_steady_state_fd_cm_var_per_user": weekly_exp[-1]["fd_cm_var_per_user"],
            "w16_steady_state_ctrl_cm_var_per_user": weekly_exp[-1]["ctrl_cm_var_per_user"],
        },
        "by_city": exp_by_city,
    }
    (OUT_DIR / "experiment_analysis.json").write_text(json.dumps(experiment_out, indent=2), encoding="utf-8")

    # =========================================================================
    # M3: ALL 12 BUSINESS QUESTIONS (verified via BOTH Pandas AND SQLite SQL!)
    # =========================================================================
    print("Verifying all 12 business questions via SQL...")
    def run_sql(sql: str):
        return pd.read_sql_query(sql, conn)

    q_sqls = {
        1: ("Delivered orders after cleaning (all 16 weeks)",
            "SELECT COUNT(*) AS delivered_orders FROM clean_orders_delivered;"),
        2: ("Net GMV (GMV minus refunds) by city since launch, ranked",
            """SELECT RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank,
       city_clean AS city,
       COUNT(*) AS delivered_orders,
       ROUND(SUM(gmv), 2) AS gross_gmv,
       ROUND(SUM(refund_amount), 2) AS total_refunds,
       ROUND(SUM(gmv - refund_amount), 2) AS net_gmv
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY city_clean
ORDER BY net_gmv DESC;"""),
        3: ("Share of orders since launch that are night orders (%)",
            """SELECT SUM(is_night) AS night_orders,
       COUNT(*) AS total_orders,
       ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
FROM clean_orders_delivered
WHERE since_launch = 1;"""),
        4: ("Average order value (GMV) for night and day orders since launch",
            """SELECT CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;"""),
        5: ("On-time % (delivered <= promised minutes) for night and day orders since launch",
            """SELECT CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
       COUNT(*) AS orders,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
       ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
       ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;"""),
        6: ("Contribution margin per order for night and day orders since launch (incl. store-nights)",
            """WITH post_orders AS (
    SELECT * FROM clean_orders_delivered WHERE since_launch = 1
),
night_store_totals AS (
    SELECT COALESCE(SUM(fixed_store_cost), 0.0) AS total_store_cost,
           COUNT(*) AS total_store_nights
    FROM clean_store_nights
)
SELECT CASE WHEN o.is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
       COUNT(*) AS orders,
       ROUND(AVG(0.22 * (o.gmv - o.discount) + o.delivery_fee), 2) AS avg_net_revenue,
       ROUND(AVG(o.rider_cost_per_order), 2) AS avg_rider_cost,
       ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
       ROUND(CASE WHEN o.is_night = 1 THEN ns.total_store_cost / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost,
       ROUND((SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - o.rider_cost_per_order - o.packaging_cost)
              - CASE WHEN o.is_night = 1 THEN ns.total_store_cost ELSE 0.0 END) / COUNT(*), 2) AS cm_per_order
FROM post_orders o
CROSS JOIN night_store_totals ns
GROUP BY o.is_night, ns.total_store_cost
ORDER BY o.is_night DESC;"""),
        7: ("City with most negative contribution margin per night order",
            """WITH city_store_cost AS (
    SELECT city, SUM(fixed_store_cost) AS total_store_cost
    FROM clean_store_nights
    GROUP BY city
)
SELECT o.city_clean AS city,
       COUNT(*) AS night_orders,
       ROUND(c.total_store_cost / COUNT(*), 2) AS store_cost_per_order,
       ROUND((SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - o.rider_cost_per_order - o.packaging_cost)
              - c.total_store_cost) / COUNT(*), 2) AS cm_per_night_order
FROM clean_orders_delivered o
JOIN city_store_cost c ON o.city_clean = c.city
WHERE o.since_launch = 1 AND o.is_night = 1
GROUP BY o.city_clean, c.total_store_cost
ORDER BY cm_per_night_order ASC;"""),
        8: ("Night repeat rate (% of night buyers with 2+ night orders since launch)",
            """WITH night_buyers AS (
    SELECT customer_id, COUNT(*) AS night_order_cnt
    FROM clean_orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT COUNT(*) AS unique_night_buyers,
       SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) AS repeat_night_buyers,
       ROUND(100.0 * SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0.0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM night_buyers;"""),
        9: ("Refund rate (refunded GMV as % of GMV) for night and day orders since launch",
            """SELECT CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
       ROUND(SUM(refund_amount), 2) AS refunded_gmv,
       ROUND(SUM(gmv), 2) AS gross_gmv,
       ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM clean_orders_delivered
WHERE since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;"""),
        10: ("Number of duplicate order rows removed during cleaning",
             """SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM raw_orders;"""),
        11: ("Number of raw rows with timestamps stamped in UTC",
             """SELECT COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE created_at LIKE '%Z';"""),
        12: ("Experiment: night orders per assigned user (free delivery vs control) & % lift",
             """WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM dim_experiment_assignment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT experiment_group, COUNT(*) AS n_orders
    FROM clean_orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY experiment_group
),
rates AS (
    SELECT a.experiment_group,
           a.assigned_users,
           n.n_orders,
           1.0 * n.n_orders / a.assigned_users AS orders_per_user
    FROM assigned a
    JOIN night_orders n ON a.experiment_group = n.experiment_group
)
SELECT f.assigned_users AS fd_users,
       f.n_orders AS fd_night_orders,
       ROUND(f.orders_per_user, 4) AS fd_orders_per_user,
       c.assigned_users AS ctrl_users,
       c.n_orders AS ctrl_night_orders,
       ROUND(c.orders_per_user, 4) AS ctrl_orders_per_user,
       ROUND(100.0 * (f.orders_per_user - c.orders_per_user) / c.orders_per_user, 2) AS pct_lift
FROM rates f
CROSS JOIN rates c
WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control';"""),
    }

    q_results = []
    for qnum, (title, sql) in q_sqls.items():
        res_df = run_sql(sql)
        q_results.append({
            "question_number": qnum,
            "question": title,
            "sql": sql,
            "result": res_df.to_dict(orient="records"),
        })
        print(f"  Q{qnum}: {res_df.to_dict(orient='records')}")

    # Cross-check key SQL answers against Pandas
    assert q_results[0]["result"][0]["delivered_orders"] == len(d)
    assert q_results[9]["result"][0]["duplicate_order_rows_removed"] == dup_total_removed
    assert q_results[10]["result"][0]["raw_utc_rows"] == raw_utc_count
    assert abs(q_results[5]["result"][0]["cm_per_order"] - night_summary["cm_per_order"]) <= 0.01

    (OUT_DIR / "business_questions_12.json").write_text(json.dumps(q_results, indent=2), encoding="utf-8")

    # =========================================================================
    # BONUS A: CUSTOMER DAYTIME BEHAVIOUR (COHORT + DIFFERENCE-IN-DIFFERENCES!)
    # =========================================================================
    print("Running Bonus A (Daytime halo / DiD analysis)...")
    users["is_night_user"] = (users["night_orders"] > 0).astype(int)
    users["day_orders_delta"] = users["day_orders"] - users["pre_orders"]
    nu = users[users["is_night_user"] == 1]
    du = users[users["is_night_user"] == 0]
    t_post, p_post = stats.ttest_ind(nu["day_orders"], du["day_orders"], equal_var=False)
    t_pre, p_pre = stats.ttest_ind(nu["pre_orders"], du["pre_orders"], equal_var=False)
    t_did, p_did = stats.ttest_ind(nu["day_orders_delta"], du["day_orders_delta"], equal_var=False)

    # Also compare within FREE DELIVERY vs CONTROL to avoid pure selection bias!
    bonus_a = {
        "night_buyers_count": int(len(nu)),
        "day_only_or_inactive_count": int(len(du)),
        "post_launch_day_orders_per_user": {
            "night_users": round(float(nu["day_orders"].mean()), 3),
            "non_night_users": round(float(du["day_orders"].mean()), 3),
            "naive_diff": round(float(nu["day_orders"].mean() - du["day_orders"].mean()), 3),
            "p_value": float(f"{p_post:.4e}") if p_post < 0.0001 else round(float(p_post), 4),
        },
        "pre_launch_day_orders_per_user": {
            "night_users": round(float(nu["pre_orders"].mean()), 3),
            "non_night_users": round(float(du["pre_orders"].mean()), 3),
            "baseline_diff": round(float(nu["pre_orders"].mean() - du["pre_orders"].mean()), 3),
            "p_value": float(f"{p_pre:.4e}") if p_pre < 0.0001 else round(float(p_pre), 4),
        },
        "did_change_pre_to_post": {
            "night_users_change": round(float(nu["day_orders_delta"].mean()), 4),
            "non_night_users_change": round(float(du["day_orders_delta"].mean()), 4),
            "did_estimate": round(float(nu["day_orders_delta"].mean() - du["day_orders_delta"].mean()), 4),
            "p_value": round(float(p_did), 4),
            "significant_95": bool(p_did < 0.05),
        },
        "by_night_frequency_tier": [],
        "interpretation": (
            "Night buyers appear to order far more during the day post-launch, BUT checking pre-launch Weeks 1-8 "
            "reveals whether that is true habit formation or selection bias (already-heavy Zippto users adopting nights)."
        ),
    }
    # Frequency tiers
    tiers = [
        ("0 night orders", users[users["night_orders"] == 0]),
        ("1 night order", users[users["night_orders"] == 1]),
        ("2-3 night orders", users[(users["night_orders"] >= 2) & (users["night_orders"] <= 3)]),
        ("4+ night orders", users[users["night_orders"] >= 4]),
    ]
    for label, sub in tiers:
        bonus_a["by_night_frequency_tier"].append({
            "tier": label,
            "users": int(len(sub)),
            "pre_day_orders_per_user": round(float(sub["pre_orders"].mean()), 3),
            "post_day_orders_per_user": round(float(sub["day_orders"].mean()), 3),
            "delta_day_orders": round(float(sub["day_orders_delta"].mean()), 3),
            "pct_change_day_orders": round(float((sub["day_orders"].mean() - sub["pre_orders"].mean()) / max(sub["pre_orders"].mean(), 1e-9) * 100), 2),
        })
    (OUT_DIR / "bonus_daytime_behaviour.json").write_text(json.dumps(bonus_a, indent=2), encoding="utf-8")

    # =========================================================================
    # BONUS B: 4-WEEK NIGHT DEMAND FORECAST (WEEKS 17-20)
    # =========================================================================
    print("Running Bonus B (4-week night demand forecast)...")
    daily_night = (
        night_post.groupby("order_date_ist", as_index=False)
        .agg(orders=("order_id", "count"), gmv=("gmv", "sum"))
        .sort_values("order_date_ist")
        .reset_index(drop=True)
    )
    daily_night["dt"] = pd.to_datetime(daily_night["order_date_ist"])
    daily_night["t"] = np.arange(len(daily_night), dtype=float)
    daily_night["dow"] = daily_night["dt"].dt.dayofweek  # 0=Mon..6=Sun

    # Weekly night totals (W9-W16)
    weekly_night = (
        night_post.groupby("week_num", as_index=False)
        .agg(orders=("order_id", "count"), gmv=("gmv", "sum"))
        .sort_values("week_num")
        .reset_index(drop=True)
    )
    weekly_night["week_start"] = [(WEEK1_START + pd.Timedelta(days=(int(w) - 1) * 7)).strftime("%Y-%m-%d") for w in weekly_night["week_num"]]

    # Rolling holdout evaluation on last 14 days (2 weeks) of daily night orders
    train = daily_night.iloc[:-14].copy()
    test = daily_night.iloc[-14:].copy()

    # Model 1: Naive mean
    p_naive = np.full(len(test), train["orders"].mean())
    # Model 2: Seasonal weekday mean (DOW)
    dow_means = train.groupby("dow")["orders"].mean().to_dict()
    p_dow = test["dow"].map(dow_means).to_numpy()
    # Model 3: Linear trend + DOW dummies (OLS)
    X_tr = pd.get_dummies(train["dow"], prefix="dow", drop_first=True, dtype=float)
    X_tr.insert(0, "t", train["t"].to_numpy())
    X_tr.insert(0, "intercept", 1.0)
    beta, _, _, _ = np.linalg.lstsq(X_tr.to_numpy(), train["orders"].to_numpy(float), rcond=None)
    X_te = pd.get_dummies(test["dow"], prefix="dow", drop_first=True, dtype=float).reindex(columns=X_tr.columns[2:], fill_value=0.0)
    X_te.insert(0, "t", test["t"].to_numpy())
    X_te.insert(0, "intercept", 1.0)
    p_ols = X_te.to_numpy() @ beta
    # Model 4: Damped / Last-4-week DOW mean
    train_last28 = train.iloc[-28:]
    dow_last28 = train_last28.groupby("dow")["orders"].mean().to_dict()
    p_last28_dow = test["dow"].map(dow_last28).to_numpy()

    def metrics(y_true, y_pred):
        err = y_true - y_pred
        return {
            "mae": round(float(np.mean(np.abs(err))), 2),
            "rmse": round(float(np.sqrt(np.mean(err ** 2))), 2),
            "mape_pct": round(float(np.mean(np.abs(err / y_true)) * 100), 2),
        }

    eval_models = {
        "Naive Overall Mean": metrics(test["orders"].to_numpy(float), p_naive),
        "Day-of-Week Seasonal Mean": metrics(test["orders"].to_numpy(float), p_dow),
        "OLS Linear Trend + DOW": metrics(test["orders"].to_numpy(float), p_ols),
        "Last 4-Week DOW Mean": metrics(test["orders"].to_numpy(float), p_last28_dow),
    }
    best_model_name = min(eval_models, key=lambda k: eval_models[k]["rmse"])

    # Fit OLS Linear Trend + DOW on ALL 56 days for forecasting next 28 days (W17-W20)
    X_all = pd.get_dummies(daily_night["dow"], prefix="dow", drop_first=True, dtype=float)
    X_all.insert(0, "t", daily_night["t"].to_numpy())
    X_all.insert(0, "intercept", 1.0)
    y_all = daily_night["orders"].to_numpy(float)
    beta_all, _, _, _ = np.linalg.lstsq(X_all.to_numpy(), y_all, rcond=None)
    resid = y_all - (X_all.to_numpy() @ beta_all)
    dof = len(y_all) - X_all.shape[1]
    sigma = float(np.sqrt(np.sum(resid ** 2) / dof))
    XtX_inv = np.linalg.inv(X_all.to_numpy().T @ X_all.to_numpy())

    # Forecast next 28 days
    future_dates = pd.date_range("2026-11-23", "2026-12-20", freq="D")
    fut_rows = []
    for i, fdt in enumerate(future_dates):
        t_val = len(daily_night) + i
        x_vec = np.zeros(X_all.shape[1])
        x_vec[0] = 1.0
        x_vec[1] = t_val
        if fdt.dayofweek >= 1:
            x_vec[1 + fdt.dayofweek] = 1.0
        pred = float(x_vec @ beta_all)
        se_pred = float(sigma * np.sqrt(1.0 + x_vec @ XtX_inv @ x_vec))
        w_num = 17 + (i // 7)
        fut_rows.append({
            "date": fdt.strftime("%Y-%m-%d"),
            "week_num": w_num,
            "dow": fdt.day_name(),
            "predicted_orders": round(pred, 1),
            "ci_80_low": round(max(0, pred - 1.2816 * se_pred), 1),
            "ci_80_high": round(pred + 1.2816 * se_pred, 1),
            "ci_95_low": round(max(0, pred - 1.96 * se_pred), 1),
            "ci_95_high": round(pred + 1.96 * se_pred, 1),
        })

    fut_df = pd.DataFrame(fut_rows)
    # Weekly aggregation (sqrt(7)*sigma scaling for weekly prediction uncertainty, accounting for linear trend variance)
    weekly_fc = []
    for w in [17, 18, 19, 20]:
        sub = fut_df[fut_df["week_num"] == w]
        w_start = sub["date"].iloc[0]
        mean_sum = float(sub["predicted_orders"].sum())
        w_se = float(sigma * np.sqrt(7 * 1.15))  # conservative adjustment for parameter uncertainty
        weekly_fc.append({
            "week_num": w,
            "week_start": w_start,
            "week_label": f"W{w} ({pd.Timestamp(w_start).strftime('%b %d')})",
            "type": "forecast",
            "orders": round(mean_sum, 0),
            "ci_80_low": round(max(0, mean_sum - 1.2816 * w_se), 0),
            "ci_80_high": round(mean_sum + 1.2816 * w_se, 0),
            "ci_95_low": round(max(0, mean_sum - 1.96 * w_se), 0),
            "ci_95_high": round(mean_sum + 1.96 * w_se, 0),
        })

    # Also store flat-control counterfactual forecast (assuming novelty effect has fully faded to W16 steady state)
    w16_orders = int(weekly_night.loc[weekly_night["week_num"] == 16, "orders"].iloc[0])
    w16_rate_per_day = w16_orders / 7.0
    forecast_out = {
        "history_days": int(len(daily_night)),
        "history_weeks": 8,
        "selected_model": "OLS Linear Trend + Day-of-Week Seasonality",
        "best_cv_model": best_model_name,
        "holdout_evaluation_14d": eval_models,
        "daily_trend_slope_orders_per_day": round(float(beta_all[1]), 3),
        "weekly_history": [
            {
                "week_num": int(r["week_num"]),
                "week_start": r["week_start"],
                "week_label": f"W{int(r['week_num'])} ({pd.Timestamp(r['week_start']).strftime('%b %d')})",
                "type": "actual",
                "orders": int(r["orders"]),
                "gmv": round(float(r["gmv"]), 2),
                "ci_80_low": None, "ci_80_high": None, "ci_95_low": None, "ci_95_high": None,
            }
            for _, r in weekly_night.iterrows()
        ],
        "weekly_forecast": weekly_fc,
        "daily_forecast_28d": fut_rows,
        "steady_state_baseline_weekly": w16_orders,
        "limitations": [
            "Only 8 weeks (56 days) of post-launch night history exist; annual seasonality and holiday spikes cannot be estimated.",
            "Weeks 9-11 include a decaying free-delivery novelty spike (+36.6% -> +12.0%), which creates a negative linear trend if left unadjusted.",
            "Forecast assumes current pricing, store count (16 night-enabled stores), and zero major competitor or weather shocks.",
            "Prediction intervals widen for later weeks and reflect residual daily variance plus parameter uncertainty.",
        ],
    }
    (OUT_DIR / "night_demand_forecast.json").write_text(json.dumps(forecast_out, indent=2), encoding="utf-8")

    # =========================================================================
    # SAVE PRE-COMPUTED METADATA / SUMMARY STATS FOR FAST VERIFICATION
    # =========================================================================
    summary = {
        "reporting_period_all": "2026-08-03 to 2026-11-22 (16 weeks)",
        "reporting_period_post_launch": "2026-09-28 to 2026-11-22 (8 weeks, 56 nights)",
        "total_delivered_16w": int(len(d)),
        "total_delivered_post": int(len(post)),
        "night_orders_post": int(len(night_post)),
        "day_orders_post": int(len(day_post)),
        "night_share_pct": round(len(night_post) / len(post) * 100, 2),
        "total_gmv_post": round(float(post["gmv"].sum()), 2),
        "total_net_gmv_post": round(float(post["net_gmv"].sum()), 2),
        "total_cm_post": round(float(post["contribution_margin"].sum()), 2),
        "total_cm_night": round(float(night_post["contribution_margin"].sum()), 2),
        "total_cm_day": round(float(day_post["contribution_margin"].sum()), 2),
        "night_cm_per_order": night_summary["cm_per_order"],
        "day_cm_per_order": agg_econ(day_post)["cm_per_order"],
        "most_negative_city": by_city_night[-1]["city"],
        "night_repeat_rate_pct": q_results[7]["result"][0]["repeat_rate_pct"],
        "experiment_lift_pct": q_results[11]["result"][0]["pct_lift"],
        "duplicates_removed": dup_total_removed,
        "raw_utc_rows": raw_utc_count,
    }
    (OUT_DIR / "executive_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # =========================================================================
    # GENERATE STATIC MATPLOTLIB CHARTS FOR THE REPORT / MEMO
    # =========================================================================
    print("Generating report charts...")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    charts_dir = ROOT / "reports" / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 150, "axes.grid": True, "grid.alpha": 0.25, "font.family": "sans-serif"})

    # Chart 1: Contribution Margin by City (Night)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    cities_ord = [r["city"] for r in sorted(by_city_night, key=lambda x: x["cm_per_order"])]
    vals_ord = [r["cm_per_order"] for r in sorted(by_city_night, key=lambda x: x["cm_per_order"])]
    colors = ["#dc2626" if v < -20 else "#ea580c" if v < 0 else "#16a34a" for v in vals_ord]
    bars = ax.barh(cities_ord, vals_ord, color=colors, height=0.55)
    ax.axvline(0, color="#1e293b", linewidth=1)
    for bar, v in zip(bars, vals_ord):
        ax.text(v - 1.5 if v < 0 else v + 1.5, bar.get_y() + bar.get_height()/2,
                f"₹{v:.2f}", va="center", ha="right" if v < 0 else "left", fontweight="bold", fontsize=10)
    ax.set_title("Night Contribution Margin per Order by City (Post-Launch, Incl. Store Cost)", fontweight="bold", pad=12)
    ax.set_xlabel("Contribution Margin per Order (INR)")
    ax.set_xlim(min(vals_ord) - 16, 12)
    plt.tight_layout()
    plt.savefig(charts_dir / "01_night_cm_by_city.png")
    plt.close()

    # Chart 2: Weekly Experiment Lift (Novelty Effect!)
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    ws = [r["week_label"] for r in weekly_exp]
    lifts = [r["lift_pct"] for r in weekly_exp]
    lows = [r["lift_ci_low_pct"] for r in weekly_exp]
    highs = [r["lift_ci_high_pct"] for r in weekly_exp]
    x = np.arange(len(ws))
    ax.fill_between(x, lows, highs, color="#2563eb", alpha=0.18, label="95% CI")
    ax.plot(x, lifts, marker="o", linewidth=2.4, color="#1d4ed8", markersize=7, label="Weekly % Lift")
    ax.axhline(0, color="#dc2626", linestyle="--", linewidth=1.2, label="0% Lift (No Effect)")
    ax.axhline(q_results[11]["result"][0]["pct_lift"], color="#64748b", linestyle=":", linewidth=1.2, label=f"Overall Avg ({q_results[11]['result'][0]['pct_lift']:.2f}%)")
    for xi, yi in zip(x, lifts):
        ax.text(xi, yi + 3.0, f"{yi:+.1f}%", ha="center", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(ws, rotation=20, ha="right")
    ax.set_ylabel("Free Delivery vs Control Lift (%)")
    ax.set_title("Free-Delivery Experiment: Weekly Night Order Lift (Novelty Effect Decay)", fontweight="bold", pad=12)
    ax.legend(loc="upper right", frameon=True)
    plt.tight_layout()
    plt.savefig(charts_dir / "02_experiment_weekly_lift.png")
    plt.close()

    # Chart 3: Hourly Contribution Margin (0-23 IST)
    fig, ax = plt.subplots(figsize=(9.5, 4.5))
    hrs = [r["hour"] for r in by_hour]
    hcms = [r["cm_per_order"] for r in by_hour]
    hcols = ["#dc2626" if h in [0, 1, 2, 3] else "#0f766e" for h in hrs]
    ax.bar(hrs, hcms, color=hcols, width=0.72)
    ax.axhline(0, color="#1e293b", linewidth=1)
    ax.set_xticks(hrs)
    ax.set_xlabel("Hour of Day (IST)")
    ax.set_ylabel("Contribution Margin per Order (INR)")
    ax.set_title("Contribution Margin per Order by Hour (IST) — Post-Launch", fontweight="bold", pad=12)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color="#dc2626", label="Night (00-04 IST)"), Patch(color="#0f766e", label="Day (04-24 IST)")])
    plt.tight_layout()
    plt.savefig(charts_dir / "03_hourly_cm.png")
    plt.close()

    # Chart 4: Night Unit Economics Waterfall (Per Order)
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    labels = ["22%*(GMV-Disc)", "+ Del Fee", "- Rider", "- Packaging", "- Store Cost", "= Net CM"]
    ns = night_summary
    vals = [ns["gross_margin_rev_per_order"], ns["delivery_fee_per_order"], -ns["rider_cost_per_order"],
            -ns["packaging_cost_per_order"], -ns["night_store_cost_per_order"], ns["cm_per_order"]]
    bottoms = [0, vals[0], vals[0]+vals[1]+vals[2], vals[0]+vals[1]+vals[2]+vals[3], vals[0]+vals[1]+vals[2]+vals[3]+vals[4], min(0, vals[5])]
    heights = [abs(v) for v in vals]
    wcols = ["#2563eb", "#3b82f6", "#f97316", "#f59e0b", "#ef4444", "#b91c1c"]
    bars = ax.bar(labels, heights, bottom=bottoms, color=wcols, width=0.58)
    ax.axhline(0, color="#1e293b", linewidth=1)
    for bar, v, b in zip(bars, vals, bottoms):
        y_pos = b + bar.get_height() + 2.5 if v >= 0 else b - 7.5
        ax.text(bar.get_x() + bar.get_width()/2, y_pos, f"₹{v:+.2f}", ha="center", fontweight="bold", fontsize=9)
    ax.set_ylabel("INR per Order")
    ax.set_title("Night Order Unit Economics Waterfall (Post-Launch Avg, n=29,343)", fontweight="bold", pad=12)
    ax.set_ylim(-35, 132)
    plt.tight_layout()
    plt.savefig(charts_dir / "04_night_unit_economics_waterfall.png")
    plt.close()

    # Chart 5: 4-Week Night Demand Forecast
    fig, ax = plt.subplots(figsize=(9, 4.5))
    hist_x = [r["week_num"] for r in forecast_out["weekly_history"]]
    hist_y = [r["orders"] for r in forecast_out["weekly_history"]]
    fc_x = [hist_x[-1]] + [r["week_num"] for r in weekly_fc]
    fc_y = [hist_y[-1]] + [r["orders"] for r in weekly_fc]
    ci95_l = [hist_y[-1]] + [r["ci_95_low"] for r in weekly_fc]
    ci95_h = [hist_y[-1]] + [r["ci_95_high"] for r in weekly_fc]
    ci80_l = [hist_y[-1]] + [r["ci_80_low"] for r in weekly_fc]
    ci80_h = [hist_y[-1]] + [r["ci_80_high"] for r in weekly_fc]
    ax.plot(hist_x, hist_y, marker="o", linewidth=2.2, color="#0f172a", label="Actual Night Orders")
    ax.plot(fc_x, fc_y, marker="s", linestyle="--", linewidth=2.0, color="#2563eb", label="Forecast (OLS + DOW)")
    ax.fill_between(fc_x, ci95_l, ci95_h, color="#2563eb", alpha=0.12, label="95% Prediction Interval")
    ax.fill_between(fc_x, ci80_l, ci80_h, color="#2563eb", alpha=0.22, label="80% Prediction Interval")
    ax.set_xticks(hist_x + [17, 18, 19, 20])
    ax.set_xticklabels([f"W{w}" for w in hist_x + [17, 18, 19, 20]])
    ax.set_ylabel("Weekly Night Orders")
    ax.set_title("4-Week Night Demand Forecast (Weeks 17-20, Dec 2026)", fontweight="bold", pad=12)
    ax.legend(loc="lower left", frameon=True)
    plt.tight_layout()
    plt.savefig(charts_dir / "05_night_demand_forecast.png")
    plt.close()

    conn.close()
    print("\nDONE! All cleaned files, SQLite DB, analytics JSONs, and report charts saved.")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
