import importlib.util as u
from pathlib import Path
import pandas as pd

RAW = Path("data/raw/extracted")
canon = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}

print("=== CITY SPELLING CHECK ACROSS ALL CSVs ===")
for f in ["orders.csv", "customers.csv", "stores.csv", "riders.csv", "experiment_assignment.csv"]:
    df = pd.read_csv(RAW / f, low_memory=False)
    print(f"FILE: {f} | rows={len(df):,}")
    if "city" in df.columns:
        nu = df["city"].nunique()
        bad = int((~df["city"].isin(canon)).sum())
        print(f"  city unique={nu}, non-canonical rows={bad:,}")
        if bad > 0:
            print("  variants:", df["city"].value_counts().to_dict())
            # Also check post-dedup non-canonical in orders.csv
            if f == "orders.csv":
                od = df.drop_duplicates(subset=["order_id"], keep="first")
                print(f"  (orders post-dedup non-canonical rows={int((~od['city'].isin(canon)).sum()):,})")
                print(f"  (orders non-test post-dedup non-canonical={int((~od.loc[~od['is_test'], 'city'].isin(canon)).sum()):,})")

o = pd.read_csv(RAW / "orders.csv", low_memory=False)
is_utc = o["created_at"].astype(str).str.endswith("Z")
ist = pd.Series(pd.NaT, index=o.index, dtype="datetime64[ns]")
ist.loc[is_utc] = (
    pd.to_datetime(o.loc[is_utc, "created_at"], utc=True)
    .dt.tz_convert("Asia/Kolkata")
    .dt.tz_localize(None)
)
ist.loc[~is_utc] = pd.to_datetime(o.loc[~is_utc, "created_at"])

od = o.drop_duplicates(subset=["order_id"], keep="first").copy()
od["ist"] = ist.loc[od.index]
deliv = od[(~od["is_test"]) & (od["status"] == "DELIVERED")].copy()
deliv["hr"] = deliv["ist"].dt.hour
deliv["min"] = deliv["ist"].dt.minute
deliv["sec"] = deliv["ist"].dt.second

post = deliv[deliv["ist"] >= "2026-09-28 00:00:00"]
print("\n=== TIME BOUNDARY CHECK (POST-LAUNCH DELIVERED) ===")
print("  hour=0 min=0:", int(((post["hr"] == 0) & (post["min"] == 0)).sum()))
print("  hour=3 min=59:", int(((post["hr"] == 3) & (post["min"] == 59)).sum()))
print("  hour=4 exact (04:00:00):", int(((post["hr"] == 4) & (post["min"] == 0) & (post["sec"] == 0)).sum()))
print("  hour=4 total:", int((post["hr"] == 4).sum()))
print("  hour=5 total:", int((post["hr"] == 5).sum()))
print("  earliest post-launch IST:", post["ist"].min())
print("  latest pre-launch IST:", deliv[deliv["ist"] < "2026-09-28 00:00:00"]["ist"].max())
print("  2026-09-28 00:00:00..00:00:59:", int(((post["ist"] >= "2026-09-28 00:00:00") & (post["ist"] < "2026-09-28 00:01:00")).sum()))
print("  2026-09-27 23:55:00..23:59:59:", int(((deliv["ist"] >= "2026-09-27 23:55:00") & (deliv["ist"] < "2026-09-28 00:00:00")).sum()))

print("\n=== REPEAT RATE CHECK (POST-LAUNCH DELIVERED) ===")
vc = post["customer_id"].value_counts()
print(f"  Overall repeat rate: {(vc >= 2).sum():,} / {len(vc):,} = {(vc >= 2).mean() * 100:.2f}%")
vcn = post[post["hr"].isin([0, 1, 2, 3])]["customer_id"].value_counts()
print(f"  Night repeat rate:   {(vcn >= 2).sum():,} / {len(vcn):,} = {(vcn >= 2).mean() * 100:.2f}%")

print("\n=== REFUND ROWS BY CITY SPELLING / DUPS / UTC ===")
raw_ref = o[o["status"] == "REFUNDED"]
print(f"  raw refund rows: {len(raw_ref):,}, unique order_id: {raw_ref['order_id'].nunique():,}")
print(f"  raw delivered rows: {(o['status']=='DELIVERED').sum():,}, unique: {o.loc[o['status']=='DELIVERED','order_id'].nunique():,}")
print(f"  raw cancelled rows: {(o['status']=='CANCELLED').sum():,}, unique: {o.loc[o['status']=='CANCELLED','order_id'].nunique():,}")
print(f"  test rows post-dedup: {od['is_test'].sum():,}, raw test rows: {o['is_test'].sum():,}")

# Verify whether any REFUNDED order has different city/timestamp from original order
orig_map = deliv[["order_id", "city", "ist", "gmv"]].copy()
ref_d = od[od["status"] == "REFUNDED"].copy()
ref_d["orig_id"] = ref_d["order_id"].str.replace(r"-R$", "", regex=True)
rm = ref_d.merge(orig_map, left_on="orig_id", right_on="order_id", suffixes=("_r", "_o"), how="left")
print(f"  orphan refunds: {rm['order_id_o'].isna().sum()}")
print(f"  refunds with negative gmv: {(rm['gmv_r'] < 0).sum()} of {len(rm)}")

print("\n=== PDF LIBRARIES AVAILABLE ===")
print({k: bool(u.find_spec(k)) for k in ["reportlab", "fpdf", "weasyprint", "matplotlib"]})
