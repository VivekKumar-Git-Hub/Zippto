import json
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("data/raw/extracted")

print("=" * 80)
print("ZIPPTO NIGHT OWL - RAW DATASET INSPECTION")
print("=" * 80)

# Load all files
cost_sheet = json.loads((RAW_DIR / "cost_sheet.json").read_text(encoding="utf-8"))
print("\n--- cost_sheet.json ---")
print(json.dumps(cost_sheet, indent=2))

for fname in ["cost_rider_by_hour.csv", "stores.csv", "riders.csv", "customers.csv", "experiment_assignment.csv", "orders.csv"]:
    path = RAW_DIR / fname
    df = pd.read_csv(path, low_memory=False)
    print(f"\n{'=' * 80}")
    print(f"FILE: {fname} | shape={df.shape}")
    print(f"Columns & dtypes:\n{df.dtypes}")
    print(f"\nNull counts:\n{df.isna().sum()}")
    print(f"\nExact duplicate rows: {df.duplicated().sum()}")
    print(f"\nFirst 5 rows:\n{df.head(5).to_string()}")
    if fname == "stores.csv":
        print("\ncity values:", df["city"].value_counts(dropna=False).to_dict())
        print("night_enabled values:", df["night_enabled"].value_counts(dropna=False).to_dict())
        print("unique store_id:", df["store_id"].nunique())
    elif fname == "riders.csv":
        print("\nunique rider_id:", df["rider_id"].nunique())
        for col in df.columns:
            if col != "rider_id" and df[col].nunique(dropna=False) <= 20:
                print(f"  {col}: {df[col].value_counts(dropna=False).to_dict()}")
    elif fname == "customers.csv":
        print("\nunique customer_id:", df["customer_id"].nunique())
        for col in df.columns:
            if col not in ("customer_id", "signup_date", "created_at") and df[col].nunique(dropna=False) <= 30:
                print(f"  {col}: {df[col].value_counts(dropna=False).to_dict()}")
        for col in df.columns:
            if "date" in col.lower() or "time" in col.lower() or "at" in col.lower():
                print(f"  {col} min/max: {df[col].dropna().min()} .. {df[col].dropna().max()}")
    elif fname == "experiment_assignment.csv":
        for col in df.columns:
            print(f"  nunique {col}: {df[col].nunique(dropna=False)}")
            if df[col].nunique(dropna=False) <= 20:
                print(f"    counts: {df[col].value_counts(dropna=False).to_dict()}")
        if "customer_id" in df.columns:
            dup_c = df["customer_id"].duplicated(keep=False).sum()
            print(f"  duplicate customer_id rows: {dup_c}")
    elif fname == "orders.csv":
        print("\nunique order_id:", df["order_id"].nunique())
        print("duplicate order_id rows (keep='first'):", df["order_id"].duplicated(keep='first').sum())
        for col in df.columns:
            nu = df[col].nunique(dropna=False)
            if nu <= 40:
                print(f"\n  {col} ({nu} unique): {df[col].value_counts(dropna=False).to_dict()}")
        print("\nNumeric summary:")
        print(df.describe(include=[np.number]).to_string())
        print("\nSample timestamps by source_system:")
        if "source_system" in df.columns:
            for sys_val, grp in df.groupby("source_system", dropna=False):
                print(f"  source_system={sys_val!r} (n={len(grp)}):")
                for c in [col for col in df.columns if "ts" in col.lower() or "time" in col.lower() or "date" in col.lower() or "at" in col.lower()]:
                    print(f"    {c} samples: {grp[c].dropna().head(3).tolist()}")
        print("\nStatus x negative GMV check:")
        if "status" in df.columns and "gmv" in df.columns:
            print(df.assign(neg_gmv=df["gmv"] < 0).groupby(["status", "neg_gmv"], dropna=False).size())
        if "order_id" in df.columns:
            print("\nSample REFUNDED rows and matching original orders:")
            ref_rows = df[df["status"].astype(str).str.upper() == "REFUNDED"] if "status" in df.columns else df.iloc[0:0]
            print(f"  Total REFUNDED rows: {len(ref_rows)}")
            if len(ref_rows) > 0:
                sample_ids = ref_rows["order_id"].head(5).tolist()
                print(df[df["order_id"].isin(sample_ids)].sort_values("order_id").to_string())
        if "is_test" in df.columns:
            print("\nis_test counts:", df["is_test"].value_counts(dropna=False).to_dict())
        # Check for test indicators across string columns
        for col in df.select_dtypes(include="object").columns:
            m = df[col].astype(str).str.contains("test", case=False, na=False).sum()
            if m > 0:
                print(f"  Column {col!r} contains 'test' in {m} rows; samples: {df.loc[df[col].astype(str).str.contains('test', case=False, na=False), col].unique()[:10]}")
