"""
PostgreSQL ETL ingestion script for Zippto Night Owl Analytics.
Uses DATABASE_URL environment variable (e.g., postgresql://user:pass@host:5432/zippto).
Preserves raw layer and loads cleaned analytical layer produced by 04_full_analytics.py.
"""
import os
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "extracted"
CLEAN_DIR = ROOT / "data" / "cleaned"
SCHEMA_SQL = ROOT / "sql" / "schema.sql"

def main():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        raise RuntimeError("Set DATABASE_URL env var (e.g., postgresql://postgres:pass@localhost:5432/zippto)")

    engine = create_engine(db_url)
    print(f"Connecting to {db_url.split('@')[-1]}...")

    with engine.begin() as conn:
        ddl = SCHEMA_SQL.read_text(encoding="utf-8")
        conn.execute(text(ddl))

    # Raw layer
    orders_raw = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    orders_raw.to_sql("orders", engine, schema="raw", if_exists="replace", index=False, chunksize=10000)

    # Dimensions
    pd.read_csv(RAW_DIR / "stores.csv").to_sql("dim_stores", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "riders.csv").to_sql("dim_riders", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "customers.csv").to_sql("dim_customers", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "experiment_assignment.csv").to_sql("dim_experiment_assignment", engine, schema="analytics", if_exists="replace", index=False)
    pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").to_sql("dim_rider_cost_by_hour", engine, schema="analytics", if_exists="replace", index=False)

    # Clean facts
    pd.read_csv(CLEAN_DIR / "orders_delivered.csv").rename(
        columns={"created_at": "created_at_raw", "created_at_ist_str": "created_at_ist", "promo_code_clean": "promo_code"}
    ).to_sql("clean_orders_delivered", engine, schema="analytics", if_exists="replace", index=False, chunksize=10000)
    pd.read_csv(CLEAN_DIR / "store_nights.csv").to_sql("clean_store_nights", engine, schema="analytics", if_exists="replace", index=False)
    print("PostgreSQL ingestion completed successfully.")

if __name__ == "__main__":
    main()
