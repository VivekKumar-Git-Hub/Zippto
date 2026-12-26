from pathlib import Path
import pandas as pd
import numpy as np

RAW = Path("data/raw/extracted")
orders = pd.read_csv(RAW / "orders.csv", low_memory=False)
customers = pd.read_csv(RAW / "customers.csv")
stores = pd.read_csv(RAW / "stores.csv")
riders = pd.read_csv(RAW / "riders.csv")
exp = pd.read_csv(RAW / "experiment_assignment.csv")

print("=== 1. DUPLICATES AUDIT ===")
print(f"Total raw rows: {len(orders)}")
print(f"Exact full-row duplicates (keep=first): {orders.duplicated(keep='first').sum()}")
print(f"order_id duplicates (keep=first): {orders['order_id'].duplicated(keep='first').sum()}")

dup_ids = orders[orders['order_id'].duplicated(keep=False)].sort_values('order_id')
# Check if rows with same order_id differ in any column
diff_cols = []
for col in orders.columns:
    if col == 'order_id':
        continue
    # Compare ignoring NaN mismatches
    n_bad = (dup_ids.groupby('order_id')[col].nunique(dropna=False) > 1).sum()
    if n_bad > 0:
        diff_cols.append((col, int(n_bad)))
print("Columns differing within duplicate order_ids:", diff_cols)
print("\nDuplicate order_id rows (keep=first) by status x is_test:")
dup_mask = orders['order_id'].duplicated(keep='first')
print(pd.crosstab(orders.loc[dup_mask, 'status'], orders.loc[dup_mask, 'is_test'], margins=True))

print("\nDuplicate order_id rows (keep=first) by source_system:")
print(orders.loc[dup_mask, 'source_system'].value_counts(dropna=False).to_dict())

print("\n=== 2. TEST ORDERS AUDIT ===")
print("is_test vs customer_id=='C_TEST_QA':")
print(pd.crosstab(orders['is_test'], orders['customer_id'] == 'C_TEST_QA', margins=True))
print("Test rows by status:")
print(orders.loc[orders['is_test'], 'status'].value_counts(dropna=False).to_dict())
print("Test rows with duplicate order_id (keep=first):", (orders['is_test'] & dup_mask).sum())

print("\n=== 3. TIMESTAMP FORMAT & UTC AUDIT ===")
has_z = orders['created_at'].astype(str).str.endswith('Z')
has_t = orders['created_at'].astype(str).str.contains('T')
print(pd.crosstab(orders['source_system'], [has_z, has_t], rownames=['source_system'], colnames=['ends_Z', 'has_T'], margins=True))
print("Any other non-standard timestamp lengths?")
print(orders['created_at'].astype(str).str.len().value_counts().to_dict())

# Parse properly to IST
utc_mask = has_z
orders['created_at_ist'] = pd.NaT
orders.loc[utc_mask, 'created_at_ist'] = (
    pd.to_datetime(orders.loc[utc_mask, 'created_at'], utc=True)
      .dt.tz_convert('Asia/Kolkata')
      .dt.tz_localize(None)
)
orders.loc[~utc_mask, 'created_at_ist'] = pd.to_datetime(orders.loc[~utc_mask, 'created_at'])
print("Null created_at_ist after parsing:", orders['created_at_ist'].isna().sum())
print("IST min:", orders['created_at_ist'].min(), "| IST max:", orders['created_at_ist'].max())
print("IST date count:", orders['created_at_ist'].dt.date.nunique())
print("Unique dates around launch (Sep 26-30):")
d_counts = orders['created_at_ist'].dt.date.value_counts().sort_index()
print(d_counts[(d_counts.index >= pd.Timestamp('2026-09-26').date()) & (d_counts.index <= pd.Timestamp('2026-09-30').date())])

# Check how many UTC rows fall into 00:00-04:00 BEFORE vs AFTER conversion
utc_raw_hour = pd.to_datetime(orders.loc[utc_mask, 'created_at'], utc=True).dt.hour
utc_ist_hour = orders.loc[utc_mask, 'created_at_ist'].dt.hour
raw_night = utc_raw_hour.isin([0,1,2,3]).sum()
ist_night = utc_ist_hour.isin([0,1,2,3]).sum()
both_night = (utc_raw_hour.isin([0,1,2,3]) & utc_ist_hour.isin([0,1,2,3])).sum()
print(f"Among {utc_mask.sum()} raw UTC rows: raw_night(0-3)={raw_night}, ist_night(0-3)={ist_night}, overlap={both_night}")

print("\n=== 4. CITY SPELLINGS & STORE CONSISTENCY ===")
city_map = {
    'Bengaluru': 'Bengaluru', 'bengaluru ': 'Bengaluru', 'Bangalore': 'Bengaluru', 'BLR': 'Bengaluru',
    'Mumbai': 'Mumbai', 'Bombay': 'Mumbai', 'mumbai': 'Mumbai',
    'Gurugram': 'Gurugram', 'Gurgaon': 'Gurugram', 'gurugram': 'Gurugram',
    'Hyderabad': 'Hyderabad', 'hyderabad ': 'Hyderabad', 'Hyd': 'Hyderabad',
}
orders['city_clean'] = orders['city'].map(city_map)
print("Unmapped cities:", orders['city_clean'].isna().sum())
non_standard_city = (orders['city'] != orders['city_clean']).sum()
print(f"Rows with non-standard city spelling (raw): {non_standard_city}")
m_store = orders.merge(stores, on='store_id', suffixes=('_ord', '_store'))
mismatch_city = (m_store['city_clean'] != m_store['city_store']).sum()
print(f"Orders where cleaned city != store city: {mismatch_city}")

print("\n=== 5. REFERENTIAL INTEGRITY ===")
non_test = orders[~orders['is_test']]
print("Non-test customer_ids missing from customers.csv:", (~non_test['customer_id'].isin(customers['customer_id'])).sum())
print("Non-test customer_ids missing from experiment_assignment.csv:", (~non_test['customer_id'].isin(exp['customer_id'])).sum())
print("Non-test store_ids missing from stores.csv:", (~non_test['store_id'].isin(stores['store_id'])).sum())
print("Non-test rider_ids missing from riders.csv:", (~non_test['rider_id'].isin(riders['rider_id'])).sum())

print("\n=== 6. REFUNDS AUDIT ===")
dedup = orders.drop_duplicates(subset=['order_id'], keep='first').copy()
dedup = dedup[~dedup['is_test']].copy()
ref = dedup[dedup['status'] == 'REFUNDED'].copy()
deliv = dedup[dedup['status'] == 'DELIVERED'].copy()
canc = dedup[dedup['status'] == 'CANCELLED'].copy()
print(f"After dedup & removing test: total={len(dedup)}, delivered={len(deliv)}, cancelled={len(canc)}, refunded={len(ref)}")

print("Refund order_id ends with -R:", ref['order_id'].str.endswith('-R').sum(), "of", len(ref))
ref['orig_order_id'] = ref['order_id'].str.replace(r'-R$', '', regex=True)
print("Unique orig_order_id in refunds:", ref['orig_order_id'].nunique())
print("Refund orig_order_id in DELIVERED:", ref['orig_order_id'].isin(deliv['order_id']).sum())
print("Refund orig_order_id in CANCELLED:", ref['orig_order_id'].isin(canc['order_id']).sum())
print("Orphan refunds (not in deliv/canc):", (~ref['orig_order_id'].isin(deliv['order_id']) & ~ref['orig_order_id'].isin(canc['order_id'])).sum())

# Compare refund GMV vs original GMV
rm = ref.merge(deliv[['order_id', 'gmv', 'discount', 'delivery_fee', 'created_at_ist', 'city_clean', 'store_id']], left_on='orig_order_id', right_on='order_id', suffixes=('_ref', '_orig'), how='left')
rm['refund_ratio'] = (-rm['gmv_ref']) / rm['gmv_orig']
print("Refund ratio summary:")
print(rm['refund_ratio'].describe())
print("Full refunds (ratio ~ 1.0):", ((rm['refund_ratio'] - 1.0).abs() < 0.01).sum())
print("Partial refunds (ratio < 0.99):", (rm['refund_ratio'] < 0.99).sum())
print("Over-refunds (ratio > 1.01):", (rm['refund_ratio'] > 1.01).sum())
print("Refund time delta (hours) summary:")
delta_h = (rm['created_at_ist_ref'] - rm['created_at_ist_orig']).dt.total_seconds() / 3600.0
print(delta_h.describe())

# Check if any DELIVERED order is night-time BEFORE launch or at non-night-enabled store
launch = pd.Timestamp('2026-09-28 00:00:00')
deliv['hour_ist'] = deliv['created_at_ist'].dt.hour
deliv['is_night'] = deliv['hour_ist'].isin([0, 1, 2, 3])
deliv['since_launch'] = deliv['created_at_ist'] >= launch
deliv = deliv.merge(stores[['store_id', 'night_enabled']], on='store_id', how='left')
print("\n=== 7. NIGHT vs DAY x LAUNCH x NIGHT_ENABLED ===")
print(pd.crosstab([deliv['since_launch'], deliv['is_night']], deliv['night_enabled'], margins=True))
print("\nPre-launch night orders hour distribution:")
print(deliv[~deliv['since_launch'] & deliv['is_night']]['hour_ist'].value_counts().sort_index())
print("Post-launch night orders hour distribution:")
print(deliv[deliv['since_launch'] & deliv['is_night']]['hour_ist'].value_counts().sort_index())

# Distinct dates since launch
post = deliv[deliv['since_launch']]
print(f"\nPost-launch date range: {post['created_at_ist'].min()} to {post['created_at_ist'].max()}")
print(f"Distinct post-launch dates: {post['created_at_ist'].dt.date.nunique()}")
print(f"Distinct post-launch night dates (with >=1 night order): {post.loc[post['is_night'], 'created_at_ist'].dt.date.nunique()}")

# Store-nights with orders vs total possible store-nights
n_enabled = stores['night_enabled'].sum()
n_dates_post = post['created_at_ist'].dt.date.nunique()
active_sn = post[post['is_night']].groupby(['store_id', post['created_at_ist'].dt.date]).size()
print(f"Night-enabled stores: {n_enabled}, post-launch days: {n_dates_post}, total possible store-nights: {n_enabled * n_dates_post}")
print(f"Active store-nights (with >=1 delivered night order): {len(active_sn)}, zero-order store-nights: {n_enabled * n_dates_post - len(active_sn)}")

# Check delivery_fee and promo_code by night/day and experiment group
post_exp = post.merge(exp, on='customer_id', how='left')
print("\n=== 8. DELIVERY FEE & PROMO BY NIGHT/DAY & EXPERIMENT GROUP ===")
print(pd.crosstab([post_exp['is_night'], post_exp['experiment_group']], post_exp['delivery_fee'], margins=True))
print("\nPromo codes by is_night:")
print(pd.crosstab(post_exp['is_night'], post_exp['promo_code'].fillna('NONE'), margins=True))

print("\n=== 9. PROMO & DISCOUNT CHECK ===")
print("Discount summary by promo_code (all delivered):")
print(deliv.groupby(deliv['promo_code'].fillna('NONE'))['discount'].describe())
