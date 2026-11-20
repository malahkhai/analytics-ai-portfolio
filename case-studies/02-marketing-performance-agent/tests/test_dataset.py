import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from src.generate_data import CHANNELS, N_DAYS, SEED, generate


class DatasetIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.out = Path(cls.directory.name)
        cls.campaign_count, cls.daily_count = generate(cls.out)
        with (cls.out / "campaigns.csv").open(newline="", encoding="utf-8") as f:
            cls.campaigns = list(csv.DictReader(f))
        with (cls.out / "campaign_daily.csv").open(newline="", encoding="utf-8") as f:
            cls.daily = list(csv.DictReader(f))

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_counts_and_channels(self):
        self.assertEqual(self.campaign_count, 30)
        self.assertEqual(self.daily_count, 5400)
        self.assertEqual(len(self.campaigns), 30)
        self.assertEqual(set(row["channel"] for row in self.daily), set(CHANNELS))
        self.assertEqual(len(set(row["date"] for row in self.daily)), N_DAYS)

    def test_grain_is_unique(self):
        keys = [(x["date"], x["campaign_id"]) for x in self.daily]
        self.assertEqual(len(keys), len(set(keys)))

    def test_funnel_bounds(self):
        for row in self.daily:
            imp, clicks, sessions = (int(row[k]) for k in ("impressions", "clicks", "sessions"))
            self.assertGreaterEqual(imp, clicks)
            self.assertGreaterEqual(clicks, sessions)
            self.assertGreaterEqual(sessions, int(row["purchases"]))
            self.assertGreaterEqual(sessions, int(row["leads"]))
            self.assertGreater(float(row["actual_spend_eur"]), 0)
            self.assertGreaterEqual(float(row["attributed_revenue_eur"]), 0)

    def test_contribution_reconciles(self):
        for row in self.daily:
            expected = (float(row["gross_profit_eur"]) - float(row["actual_spend_eur"])
                        - float(row["variable_platform_fee_eur"]))
            self.assertAlmostEqual(expected, float(row["contribution_after_media_eur"]), places=2)

    def test_simulated_reach_not_falsely_zero_filled(self):
        for row in self.daily:
            if row["channel"] in ("Paid Search", "Affiliate", "Retail Media"):
                self.assertEqual(row["estimated_reach"], "")

    def test_repeatable_seed(self):
        with tempfile.TemporaryDirectory() as another:
            other = Path(another)
            generate(other)
            for filename in ("campaigns.csv", "campaign_daily.csv", "crm_leads.csv", "crm_opportunities.csv"):
                a = hashlib.sha256((self.out / filename).read_bytes()).digest()
                b = hashlib.sha256((other / filename).read_bytes()).digest()
                self.assertEqual(a, b, f"{filename} must be reproducible")


if __name__ == "__main__":
    unittest.main()
