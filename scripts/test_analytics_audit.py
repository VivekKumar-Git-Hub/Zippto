"""
Automated Analytical Unit Tests (Part 13) for Zippto Night Owl.
Tests: duplicate removal, test exclusion, UTC->IST conversion, midnight & 04:00 boundaries,
refund aggregation, GMV reconciliation, AOV, night vs overall repeat rate, on-time & SLA breach,
contribution margin, zero-order store-night safe allocation, experiment stats & CIs.
"""
import json
import sqlite3
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "zippto.db"
ANALYTICS = ROOT / "data" / "analytics"


def allocate_store_night_cost_safe(orders_df: pd.DataFrame, store_nights_df: pd.DataFrame, fixed_cost=2300.0):
    """
    Reference helper demonstrating zero-order store-night safe allocation:
    - Never divides by zero for store-nights with 0 orders.
    - Retains zero-order store-night fixed costs in aggregate night profitability.
    """
    active = orders_df.groupby(["store_id", "order_date_ist"]).size().reset_index(name="cnt")
    sn = store_nights_df.merge(active, on=["store_id", "order_date_ist"], how="left")
    sn["cnt"] = sn["cnt"].fillna(0).astype(int)
    sn["fixed_cost"] = fixed_cost
    sn["per_order_alloc"] = np.where(sn["cnt"] > 0, sn["fixed_cost"] / sn["cnt"], 0.0)
    zero_order_cost = float(sn.loc[sn["cnt"] == 0, "fixed_cost"].sum())
    total_fixed = float(sn["fixed_cost"].sum())
    orders_with_alloc = orders_df.merge(sn[["store_id", "order_date_ist", "per_order_alloc"]], on=["store_id", "order_date_ist"], how="left")
    return orders_with_alloc, zero_order_cost, total_fixed


class TestZipptoAnalyticsAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = sqlite3.connect(DB_PATH)
        cls.deliv = pd.read_sql_query("SELECT * FROM clean_orders_delivered", cls.conn)
        cls.post = cls.deliv[cls.deliv["since_launch"] == 1]
        cls.night = cls.post[cls.post["is_night"] == 1]
        cls.day = cls.post[cls.post["is_night"] == 0]
        cls.sn = pd.read_sql_query("SELECT * FROM clean_store_nights", cls.conn)
        cls.exp = pd.read_sql_query("SELECT * FROM dim_experiment_assignment", cls.conn)
        cls.raw = pd.read_sql_query("SELECT order_id, created_at, is_test, status FROM raw_orders", cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_duplicate_removal_and_uniqueness(self):
        self.assertEqual(len(self.raw) - self.raw["order_id"].nunique(), 3702)
        self.assertEqual(self.deliv["order_id"].duplicated().sum(), 0)

    def test_test_orders_excluded(self):
        self.assertEqual((self.deliv["customer_id"] == "C_TEST_QA").sum(), 0)

    def test_utc_to_ist_conversion_and_count(self):
        self.assertEqual(int(self.raw["created_at"].str.endswith("Z").sum()), 102224)
        sample_utc = pd.to_datetime("2026-09-27T18:30:00Z", utc=True).tz_convert("Asia/Kolkata").tz_localize(None)
        self.assertEqual(sample_utc, pd.Timestamp("2026-09-28 00:00:00"))
        sample_04 = pd.to_datetime("2026-09-27T22:30:00Z", utc=True).tz_convert("Asia/Kolkata").tz_localize(None)
        self.assertEqual(sample_04.hour, 4)

    def test_midnight_and_0400_boundaries(self):
        # Night strictly [00:00:00, 04:00:00)
        self.assertTrue((self.deliv.loc[self.deliv["is_night"] == 1, "hour_ist"].isin([0, 1, 2, 3])).all())
        self.assertFalse((self.deliv.loc[self.deliv["is_night"] == 0, "hour_ist"].isin([0, 1, 2, 3])).any())
        self.assertGreaterEqual(self.post["created_at_ist"].min(), "2026-09-28 00:00:00")
        self.assertLess(self.deliv.loc[self.deliv["since_launch"] == 0, "created_at_ist"].max(), "2026-09-28 00:00:00")

    def test_refund_aggregation_and_gmv_reconciliation(self):
        refunds = pd.read_sql_query("SELECT * FROM clean_orders_refunds", self.conn)
        self.assertEqual(len(refunds), 10005)
        self.assertAlmostEqual(float(self.deliv["refund_amount"].sum()), float(refunds["refund_amount"].sum()), places=2)
        self.assertAlmostEqual(
            float((self.deliv["gmv"] - self.deliv["refund_amount"]).sum()),
            float(self.deliv["net_gmv"].sum()),
            places=1,
        )

    def test_aov_calculation(self):
        self.assertAlmostEqual(float(self.night["gmv"].mean()), 475.08, places=2)
        self.assertAlmostEqual(float(self.day["gmv"].mean()), 575.30, places=2)

    def test_night_vs_overall_repeat_rate_distinct(self):
        overall_vc = self.post["customer_id"].value_counts()
        night_vc = self.night["customer_id"].value_counts()
        overall_rep = (overall_vc >= 2).mean() * 100
        night_rep = (night_vc >= 2).mean() * 100
        self.assertAlmostEqual(overall_rep, 84.40, places=2)
        self.assertAlmostEqual(night_rep, 85.72, places=2)
        self.assertNotAlmostEqual(overall_rep, night_rep, places=1)

    def test_on_time_and_sla_breach(self):
        ot_n = (self.night["delivered_minutes"] <= self.night["promised_minutes"]).mean() * 100
        ot_d = (self.day["delivered_minutes"] <= self.day["promised_minutes"]).mean() * 100
        self.assertAlmostEqual(ot_n, 80.31, places=2)
        self.assertAlmostEqual(ot_d, 66.58, places=2)
        self.assertAlmostEqual(100 - ot_n, 19.69, places=2)
        self.assertAlmostEqual(100 - ot_d, 33.42, places=2)

    def test_contribution_margin_and_store_night_reconciliation(self):
        self.assertEqual(len(self.sn), 896)
        self.assertAlmostEqual(float(self.sn["fixed_store_cost"].sum()), 2060800.0, places=2)
        self.assertAlmostEqual(float(self.night["night_store_cost_alloc"].sum()), 2060800.0, places=2)
        self.assertAlmostEqual(float(self.night["contribution_margin"].mean()), -21.52, places=2)
        self.assertAlmostEqual(float(self.day["contribution_margin"].mean()), 97.17, places=2)

    def test_zero_order_store_night_safe_allocation(self):
        synth_orders = pd.DataFrame([
            {"store_id": "S1", "order_date_ist": "2026-10-01"},
            {"store_id": "S1", "order_date_ist": "2026-10-01"},
        ])
        synth_sn = pd.DataFrame([
            {"store_id": "S1", "order_date_ist": "2026-10-01"},
            {"store_id": "S2", "order_date_ist": "2026-10-01"},  # ZERO orders!
        ])
        alloc_df, zero_cost, total_fixed = allocate_store_night_cost_safe(synth_orders, synth_sn, fixed_cost=2300.0)
        self.assertEqual(total_fixed, 4600.0)
        self.assertEqual(zero_cost, 2300.0)
        self.assertTrue(np.isfinite(alloc_df["per_order_alloc"]).all())
        self.assertAlmostEqual(float(alloc_df["per_order_alloc"].sum()) + zero_cost, 4600.0, places=2)

    def test_experiment_denominators_and_cis(self):
        grp_counts = self.exp["experiment_group"].value_counts()
        self.assertEqual(int(grp_counts["free_delivery"]), 21098)
        self.assertEqual(int(grp_counts["control"]), 20902)
        exp_json = json.loads((ANALYTICS / "experiment_analysis.json").read_text(encoding="utf-8"))
        itt = next(m for m in exp_json["metrics"] if "ITT" in m["metric"])
        self.assertAlmostEqual(itt["rel_lift_pct"], 14.85, places=2)
        self.assertLess(itt["bootstrap_ci_95"][0], itt["abs_diff"])
        self.assertGreater(itt["bootstrap_ci_95"][1], itt["abs_diff"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
