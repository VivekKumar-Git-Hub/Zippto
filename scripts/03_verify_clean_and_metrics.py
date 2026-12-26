import json
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

RAW = Path("data/raw/extracted")
orders = pd.read_csv(RAW / "orders.csv", low_memory=False)
customers = pd.read_csv(RAW / "customers.csv")
stores = pd.read_csv(RAW / "stores.csv")
riders = pd.read_csv(RAW / "riders.csv")
exp = pd.read_csv(RAW / "experiment_assignment.csv")
rider_cost = pd.read_csv(RAW / "cost_rider_by_hour.csv")
cost_sheet = json.loads((RAW / "cost_sheet.json").read_text(encoding="utf-8"))

CITY_MAP = {
    'Bengaluru': 'Bengaluru', 'bengaluru ': 'Bengaluru', 'Bangalore': 'Bengaluru', 'BLR': 'Bengaluru',
    'Mumbai': 'Mumbai', 'Bombay': 'Mumbai', 'mumbai': 'Mumbai',
    'Gurugram': 'Gurugram', 'Gurgaon': 'Gurugram', 'gurugram': 'Gurugram',
    'Hyderabad': 'Hyderabad', 'hyderabad ': 'Hyderabad', 'Hyd': 'Hyderabad',
}

# Normalize city & timestamps BEFORE dedup check
orders['city_clean'] = orders['city'].map(CITY_MAP)
orders['is_utc'] = orders['created_at'].astype(str).str.endswith('Z')
orders['created_at_ist'] = pd.NaT
orders.loc[orders['is_utc'], 'created_at_ist'] = (
    pd.to_datetime(orders.loc[orders['is_utc'], 'created_at'], utc=True)
      .dt.tz_convert('Asia/Kolkata')
      .dt.tz_localize(None)
)
orders.loc[~orders['is_utc'], 'created_at_ist'] = pd.to_datetime(orders.loc[~orders['is_utc'], 'created_at'])

# Verify semantic equivalence of duplicate order_ids after cleaning
dup_ids = orders[orders['order_id'].duplicated(keep=False)]
sem_diffs = []
for col in ['customer_id', 'store_id', 'rider_id', 'city_clean', 'created_at_ist', 'status', 'gmv', 'discount', 'delivery_fee', 'promo_code', 'promised_minutes', 'delivered_minutes', 'is_test']:
    n_bad = (dup_ids.groupby('order_id')[col].nunique(dropna=False) > 1).sum()
    if n_bad > 0:
        sem_diffs.append((col, int(n_bad)))
print("Semantic differences within duplicate order_ids AFTER cleaning:", sem_diffs)

# Also check if any store-night in raw non-test delivered has 0 orders (we saw 896/896 active). Let's check min orders per store-night!
# Check exact dedup counts in BOTH orders of operations
dedup_first = orders.drop_duplicates(subset=['order_id'], keep='first').copy()
no_test_first = dedup_first[~dedup_first['is_test']].copy()

no_test_alt = orders[~orders['is_test']].copy()
removed_test_alt = len(orders) - len(no_test_alt)
dedup_alt = no_test_alt.drop_duplicates(subset=['order_id'], keep='first').copy()
removed_dup_alt = len(no_test_alt) - len(dedup_alt)

print(f"\nOrder A (dedup then drop test): raw={len(orders)} -> dedup={len(dedup_first)} (removed {len(orders)-len(dedup_first)} dups) -> drop_test={len(no_test_first)} (removed {len(dedup_first)-len(no_test_first)} test)")
print(f"Order B (drop test then dedup): raw={len(orders)} -> drop_test={len(no_test_alt)} (removed {removed_test_alt} test) -> dedup={len(dedup_alt)} (removed {removed_dup_alt} dups)")
print("Same final row count:", len(no_test_first) == len(dedup_alt))

# Split statuses
deliv = no_test_first[no_test_first['status'] == 'DELIVERED'].copy()
refunds = no_test_first[no_test_first['status'] == 'REFUNDED'].copy()
cancelled = no_test_first[no_test_first['status'] == 'CANCELLED'].copy()

# Link refunds to delivered orders
refunds['orig_order_id'] = refunds['order_id'].str.replace(r'-R$', '', regex=True)
refund_agg = refunds.groupby('orig_order_id', as_index=False).agg(
    refund_amount=('gmv', lambda s: -s.sum()),
    refund_count=('order_id', 'count'),
    refund_created_at_ist=('created_at_ist', 'min'),
)

deliv = deliv.merge(refund_agg, left_on='order_id', right_on='orig_order_id', how='left')
deliv['refund_amount'] = deliv['refund_amount'].fillna(0.0)
deliv['is_refunded'] = deliv['refund_count'].fillna(0) > 0
deliv['hour_ist'] = deliv['created_at_ist'].dt.hour
deliv['order_date_ist'] = deliv['created_at_ist'].dt.date
deliv['is_night'] = deliv['hour_ist'].isin([0, 1, 2, 3])
LAUNCH = pd.Timestamp('2026-09-28 00:00:00')
deliv['since_launch'] = deliv['created_at_ist'] >= LAUNCH
deliv['week_num'] = ((deliv['created_at_ist'] - pd.Timestamp('2026-08-03 00:00:00')).dt.days // 7) + 1
deliv['is_on_time'] = deliv['delivered_minutes'] <= deliv['promised_minutes']

deliv = deliv.merge(stores[['store_id', 'night_enabled']], on='store_id', how='left')
deliv = deliv.merge(rider_cost, on='hour_ist' if 'hour_ist' in rider_cost.columns else None, left_on='hour_ist', right_on='hour', how='left').drop(columns=['hour'])
deliv = deliv.merge(exp[['customer_id', 'experiment_group']], on='customer_id', how='left')

print(f"\n=== WEEK RANGE CHECK ===")
print(deliv.groupby(['week_num', 'since_launch'])['order_date_ist'].agg(['min', 'max', 'count']).to_string())

# Post-launch delivered
post = deliv[deliv['since_launch']].copy()

# Store-night cost allocation
night_store_cost = cost_sheet['night_store_cost_per_store_per_night_inr']  # 2300.0
gm_rate = cost_sheet['gross_margin_on_goods']  # 0.22
pkg_cost = cost_sheet['packaging_cost_per_order']  # 7.0

post_night_sn = post[post['is_night']].groupby(['store_id', 'order_date_ist']).size().reset_index(name='sn_orders')
print(f"\nStore-nights min/median/max orders: {post_night_sn['sn_orders'].min()} / {post_night_sn['sn_orders'].median()} / {post_night_sn['sn_orders'].max()}")
print(f"Store-nights count: {len(post_night_sn)} (expected 16*56=896)")
print(f"Total night store cost (896 * 2300): {16 * 56 * night_store_cost:,.2f}")
print(f"Per-store-night cost range: {2300/post_night_sn['sn_orders'].max():.2f} to {2300/post_night_sn['sn_orders'].min():.2f}")

# Check by city orders per store-night
sn_city = post_night_sn.merge(stores[['store_id', 'city']], on='store_id')
print("\nOrders per store-night by city:")
print(sn_city.groupby('city')['sn_orders'].describe().to_string())

# Attach store-night allocated cost to night orders
post = post.merge(post_night_sn, on=['store_id', 'order_date_ist'], how='left')
post['night_store_cost_alloc'] = np.where(post['is_night'], night_store_cost / post['sn_orders'], 0.0)
post['packaging_cost'] = pkg_cost

# Compute contribution margin variants
post['net_rev_no_ref'] = gm_rate * (post['gmv'] - post['discount']) + post['delivery_fee']
post['cm_v1_no_refund'] = post['net_rev_no_ref'] - post['rider_cost_per_order'] - post['packaging_cost'] - post['night_store_cost_alloc']

post['net_rev_after_ref_gm'] = gm_rate * (post['gmv'] - post['refund_amount'] - post['discount']) + post['delivery_fee']
post['cm_v2_refund_gm'] = post['net_rev_after_ref_gm'] - post['rider_cost_per_order'] - post['packaging_cost'] - post['night_store_cost_alloc']

post['cm_v3_refund_full'] = post['net_rev_no_ref'] - post['refund_amount'] - post['rider_cost_per_order'] - post['packaging_cost'] - post['night_store_cost_alloc']

print("\n" + "="*80)
print("THE 12 BUSINESS QUESTIONS")
print("="*80)
print(f"Q1  Delivered orders after cleaning (16 weeks): {len(deliv):,}")

q2 = post.groupby('city_clean').agg(
    orders=('order_id', 'count'),
    gmv=('gmv', 'sum'),
    refunds=('refund_amount', 'sum'),
).assign(net_gmv=lambda d: d['gmv'] - d['refunds']).sort_values('net_gmv', ascending=False)
print("\nQ2  Net GMV by city since launch (ranked):")
print(q2.to_string())

n_post = len(post)
n_night = int(post['is_night'].sum())
n_day = int((~post['is_night']).sum())
print(f"\nQ3  Night share since launch: {n_night:,} / {n_post:,} = {n_night/n_post*100:.4f}%")

print(f"\nQ4  AOV (GMV) since launch: Night = ₹{post.loc[post['is_night'], 'gmv'].mean():.2f}, Day = ₹{post.loc[~post['is_night'], 'gmv'].mean():.2f}")

ot_n = post.loc[post['is_night'], 'is_on_time'].mean() * 100
ot_d = post.loc[~post['is_night'], 'is_on_time'].mean() * 100
ot_n_lt = (post.loc[post['is_night'], 'delivered_minutes'] < post.loc[post['is_night'], 'promised_minutes']).mean() * 100
ot_d_lt = (post.loc[~post['is_night'], 'delivered_minutes'] < post.loc[~post['is_night'], 'promised_minutes']).mean() * 100
print(f"\nQ5  On-time % (<= promised) since launch: Night = {ot_n:.2f}%, Day = {ot_d:.2f}%")
print(f"    (Check strict < promised:             Night = {ot_n_lt:.2f}%, Day = {ot_d_lt:.2f}%)")

print("\nQ6  Contribution margin per order since launch (COMPARISON OF REFUND TREATMENTS):")
for label, col in [('v1: Cost-sheet exact (no refund deduction)', 'cm_v1_no_refund'),
                   ('v2: 22% on (GMV - Refund - Discount)', 'cm_v2_refund_gm'),
                   ('v3: Full refund deducted from net rev', 'cm_v3_refund_full')]:
    print(f"  {label}: Night = ₹{post.loc[post['is_night'], col].mean():.2f}, Day = ₹{post.loc[~post['is_night'], col].mean():.2f}")

print("\n    Breakdown per order (Night vs Day):")
for grp_name, mask in [('Night', post['is_night']), ('Day', ~post['is_night'])]:
    sub = post[mask]
    print(f"    {grp_name} (n={len(sub):,}): GMV={sub['gmv'].mean():.2f}, Disc={sub['discount'].mean():.2f}, Ref={sub['refund_amount'].mean():.2f}, "
          f"22%*(GMV-Disc)={(gm_rate*(sub['gmv']-sub['discount'])).mean():.2f}, DelFee={sub['delivery_fee'].mean():.2f}, "
          f"NetRev={sub['net_rev_no_ref'].mean():.2f}, Rider={sub['rider_cost_per_order'].mean():.2f}, "
          f"Pkg={sub['packaging_cost'].mean():.2f}, NightStore={sub['night_store_cost_alloc'].mean():.2f}, "
          f"CM_v1={sub['cm_v1_no_refund'].mean():.2f}, CM_v2={sub['cm_v2_refund_gm'].mean():.2f}, CM_v3={sub['cm_v3_refund_full'].mean():.2f}")

print("\nQ7  Night CM per order by city (all 3 variants):")
q7 = post[post['is_night']].groupby('city_clean').agg(
    night_orders=('order_id', 'count'),
    gmv_mean=('gmv', 'mean'),
    disc_mean=('discount', 'mean'),
    delfee_mean=('delivery_fee', 'mean'),
    refund_mean=('refund_amount', 'mean'),
    store_alloc_mean=('night_store_cost_alloc', 'mean'),
    cm_v1=('cm_v1_no_refund', 'mean'),
    cm_v2=('cm_v2_refund_gm', 'mean'),
    cm_v3=('cm_v3_refund_full', 'mean'),
).sort_values('cm_v1')
print(q7.to_string())

ncust_orders = post[post['is_night']].groupby('customer_id').size()
print(f"\nQ8  Night repeat rate: {(ncust_orders >= 2).sum():,} / {len(ncust_orders):,} = {(ncust_orders >= 2).mean()*100:.2f}%")

rr_n = post.loc[post['is_night'], 'refund_amount'].sum() / post.loc[post['is_night'], 'gmv'].sum() * 100
rr_d = post.loc[~post['is_night'], 'refund_amount'].sum() / post.loc[~post['is_night'], 'gmv'].sum() * 100
# Also check count-based refund rate just for info
rc_n = post.loc[post['is_night'], 'is_refunded'].mean() * 100
rc_d = post.loc[~post['is_night'], 'is_refunded'].mean() * 100
print(f"\nQ9  Refund rate (GMV-weighted) since launch: Night = {rr_n:.2f}%, Day = {rr_d:.2f}%")
print(f"    (Check count-based refund %:             Night = {rc_n:.2f}%, Day = {rc_d:.2f}%)")

print(f"\nQ10 Duplicate order rows removed: {len(orders) - len(dedup_first):,} (of which {removed_dup_alt:,} non-test, 17 test)")
print(f"Q11 Raw rows with timestamps in UTC: {int(orders['is_utc'].sum()):,}")

# Q12 Experiment
exp_users = exp['experiment_group'].value_counts()
night_by_grp = post[post['is_night']].groupby('experiment_group').size()
fd_rate = night_by_grp['free_delivery'] / exp_users['free_delivery']
ct_rate = night_by_grp['control'] / exp_users['control']
lift = (fd_rate - ct_rate) / ct_rate * 100
print(f"\nQ12 Experiment (night orders per assigned user since launch):")
print(f"    free_delivery: {night_by_grp['free_delivery']:,} / {exp_users['free_delivery']:,} = {fd_rate:.4f}")
print(f"    control:       {night_by_grp['control']:,} / {exp_users['control']:,} = {ct_rate:.4f}")
print(f"    % lift:        {lift:+.2f}%")

# Quick check of delivered_minutes distribution for night vs day
print("\n=== EXTRA: CHECK DELIVERED_MINUTES BY NIGHT/DAY ===")
print(post.groupby('is_night')['delivered_minutes'].describe().to_string())
print("\n=== EXTRA: CHECK WEEKLY EXPERIMENT LIFT ===")
wk = post[post['is_night']].groupby(['week_num', 'experiment_group']).size().unstack(fill_value=0)
wk['fd_per_user'] = wk['free_delivery'] / exp_users['free_delivery']
wk['ct_per_user'] = wk['control'] / exp_users['control']
wk['lift_pct'] = (wk['fd_per_user'] - wk['ct_per_user']) / wk['ct_per_user'] * 100
print(wk.to_string())
