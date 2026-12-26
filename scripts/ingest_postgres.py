"""
PostgreSQL ETL ingestion script for Zippto Night Owl Analytics.
Uses DATABASE_URL environment variable (e.g., postgresql://user:pass@host:5432/zippto?sslmode=require).
Loads raw layer (raw.orders) and cleaned analytical layer (analytics.*) with NUMERIC types
so ROUND(AVG(...), 2) and integer 0/1 flags behave identically to the local SQLite mirror.
"""
import os
from pathlib import Path
import pandas as pd
from sqlalchemy import BigInteger, Integer, Numeric, Text, create_engine, text

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "extracted"
CLEAN_DIR = ROOT / "data" / "cleaned"

def main():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        raise RuntimeError("Set DATABASE_URL env var (e.g., postgresql://postgres:pass@host:5432/zippto?sslmode=require)")

    # Normalize postgres:// -> postgresql:// for SQLAlchemy
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)

    engine = create_engine(db_url)
    print(f"Connecting to {db_url.split('@')[-1]}...")

    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS raw;"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS analytics;"))

    # 1. Raw layer (is_test stored as 0/1 integer to stay consistent with AskDataService SQL)
    orders_raw = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    orders_raw["is_test"] = orders_raw["is_test"].astype(int)
    orders_raw.to_sql("orders", engine, schema="raw", if_exists="replace", index=False, chunksize=10000)

    # 2. Dimensions
    stores_df = pd.read_csv(RAW_DIR / "stores.csv")
    stores_df["night_enabled"] = stores_df["night_enabled"].astype(int)
    stores_df.to_sql("dim_stores", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "riders.csv").to_sql("dim_riders", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "customers.csv").to_sql("dim_customers", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "experiment_assignment.csv").to_sql("dim_experiment_assignment", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").to_sql(
        "dim_rider_cost_by_hour", engine, schema="analytics", if_exists="replace", index=False,
        dtype={"hour": Integer(), "rider_cost_per_order": Numeric(8, 2)},
    )

    # 3. Clean delivered facts (NUMERIC columns so PostgreSQL ROUND(AVG/SUM, 2) works natively!)
    deliv_df = pd.read_csv(CLEAN_DIR / "orders_delivered.csv").rename(
        columns={"created_at": "created_at_raw", "created_at_ist_str": "created_at_ist", "promo_code_clean": "promo_code"}
    )
    deliv_dtype = {
        "order_id": Text(), "customer_id": Text(), "store_id": Text(), "rider_id": Text(),
        "city_raw": Text(), "city_clean": Text(), "created_at_raw": Text(), "created_at_ist": Text(),
        "source_system": Text(), "is_utc": Integer(), "status": Text(),
        "gmv": Numeric(12, 2), "discount": Numeric(12, 2), "delivery_fee": Numeric(12, 2),
        "promo_code": Text(), "promised_minutes": Integer(), "delivered_minutes": Numeric(6, 2),
        "refund_amount": Numeric(12, 2), "is_refunded": Integer(), "net_gmv": Numeric(12, 2),
        "hour_ist": Integer(), "hour_band": Text(), "order_date_ist": Text(), "day_of_week": Text(),
        "is_weekend": Integer(), "is_night": Integer(), "since_launch": Integer(), "week_num": Integer(),
        "is_on_time": Integer(), "night_enabled": Integer(), "experiment_group": Text(),
        "rider_cost_per_order": Numeric(8, 2), "packaging_cost": Numeric(8, 2),
        "night_store_cost_alloc": Numeric(12, 4), "gross_margin_rev": Numeric(12, 4),
        "net_revenue": Numeric(12, 4), "contribution_margin": Numeric(12, 4),
        "cm_before_store_cost": Numeric(12, 4), "cm_refund_gm_adj": Numeric(12, 4),
        "cm_refund_full_adj": Numeric(12, 4),
    }
    deliv_df["is_utc"] = deliv_df["is_utc"].astype(int)
    deliv_df.to_sql("clean_orders_delivered", engine, schema="analytics", if_exists="replace", index=False, chunksize=10000, dtype=deliv_dtype)

    # 4. Clean store-nights (all 896 store-nights including zero-order nights)
    sn_df = pd.read_csv(CLEAN_DIR / "store_nights.csv")
    sn_dtype = {
        "store_id": Text(), "city": Text(), "order_date_ist": Text(), "week_num": Integer(),
        "night_orders": Integer(), "is_zero_order": Integer(),
        "gmv": Numeric(12, 2), "discount": Numeric(12, 2), "delivery_fee": Numeric(12, 2),
        "refund_amount": Numeric(12, 2), "rider_cost": Numeric(12, 2), "packaging_cost": Numeric(12, 2),
        "fixed_store_cost": Numeric(10, 2), "net_revenue_exact": Numeric(12, 4),
        "cm_before_store_cost": Numeric(12, 4), "contribution_margin": Numeric(12, 4),
    }
    sn_df.to_sql("clean_store_nights", engine, schema="analytics", if_exists="replace", index=False, dtype=sn_dtype)

    # 5. Clean refunds & cancelled audit tables
    if (CLEAN_DIR / "orders_refunds.csv").exists():
        pd.read_csv(CLEAN_DIR / "orders_refunds.csv").to_sql("clean_orders_refunds", engine, schema="analytics", if_exists="replace", index=False)
    if (CLEAN_DIR / "orders_cancelled.csv").exists():
        pd.read_csv(CLEAN_DIR / "orders_cancelled.csv").to_sql("clean_orders_cancelled", engine, schema="analytics", if_exists="replace", index=False)

    # 6. Indexes + compatibility view analytics.raw_orders
    with engine.begin() as conn:
        for ddl in [
            "CREATE INDEX IF NOT EXISTS idx_deliv_since_launch ON analytics.clean_orders_delivered(since_launch)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_city ON analytics.clean_orders_delivered(city_clean)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_week ON analytics.clean_orders_delivered(week_num)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_hour_band ON analytics.clean_orders_delivered(hour_band)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_exp ON analytics.clean_orders_delivered(experiment_group)",
            "CREATE INDEX IF NOT EXISTS idx_deliv_cust ON analytics.clean_orders_delivered(customer_id)",
            "CREATE INDEX IF NOT EXISTS idx_sn_city ON analytics.clean_store_nights(city)",
            "CREATE INDEX IF NOT EXISTS idx_sn_week ON analytics.clean_store_nights(week_num)",
            "CREATE INDEX IF NOT EXISTS idx_raw_order_id ON raw.orders(order_id)",
            "CREATE OR REPLACE VIEW analytics.raw_orders AS SELECT * FROM raw.orders",
        ]:
            conn.execute(text(ddl))

    print("PostgreSQL ingestion completed successfully (all NUMERIC types, indexes, and raw_orders view created).")

if __name__ == "__main__":
    main()
