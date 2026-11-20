import unittest
from decimal import Decimal

from src.streamlit_budget_adapter import CHANNELS, OBJECTIVE_LABELS, channel_history, compare, load_inputs


class StreamlitBudgetAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_inputs()

    def test_exactly_six_existing_channels(self):
        self.assertEqual(len(CHANNELS), 6)
        self.assertNotIn("CRM / Email", CHANNELS)

    def test_historical_revenue_and_contribution_reconcile(self):
        rows = channel_history(self.data)
        self.assertEqual(len(rows), 6)
        revenue = sum(Decimal(str(r["Associated revenue (€)"])) for r in rows)
        contribution = sum(Decimal(str(r["Indicative contribution (€)"])) for r in rows)
        self.assertAlmostEqual(float(revenue), 8336125.27, delta=0.02)
        self.assertAlmostEqual(float(contribution), 599178.13, delta=0.02)

    def test_engine_reused_for_three_scenario_comparison(self):
        eligible = ["Paid Search", "Paid Social", "Retail Media"]
        result = compare(self.data, 50000, eligible,
                         {"Paid Search": 30000, "Paid Social": 10000, "Retail Media": 10000},
                         "contribution")
        self.assertEqual(set(result["summary"]), {"manual", "recommended", "proportional"})
        self.assertEqual(result["eligible_channels"], eligible)
        self.assertFalse(any(r["extrapolation_campaign_ids"] for r in result["summary"].values()))

    def test_reject_unknown_objective_or_empty_channels(self):
        with self.assertRaises(ValueError):
            compare(self.data, 50000, ["Paid Search"], {"Paid Search": 10000}, "pretend_roi")
        with self.assertRaises(ValueError):
            compare(self.data, 50000, [], {}, "contribution")

if __name__ == "__main__":
    unittest.main()
