import unittest
from decimal import Decimal
from pathlib import Path

from src.budget_comparison import compare_allocations
from src.budget_response_model import build_report, read_rows

ROOT = Path(__file__).resolve().parents[1]


class BudgetComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = ROOT / "data"
        cls.campaigns = read_rows(d / "campaigns.csv")
        cls.daily = read_rows(d / "campaign_daily.csv")
        cls.leads = read_rows(d / "crm_leads.csv")
        cls.opps = read_rows(d / "crm_opportunities.csv")
        cls.calibration = build_report(cls.daily, cls.leads, cls.opps)

    def compare(self, manual=None, budget="50000.00", channels=None, objective="contribution"):
        if manual is None:
            manual = {"Paid Search": "30000.00", "Paid Social": "10000.00", "Retail Media": "10000.00"}
        if channels is None:
            channels = list(manual)
        return compare_allocations(self.campaigns, self.daily, self.leads, self.opps,
                                   self.calibration, budget, manual, channels, objective)

    def test_three_scenario_summaries(self):
        report = self.compare()
        self.assertEqual(set(report["summary"]), {"manual", "recommended", "proportional"})
        self.assertEqual(report["requested_additional_budget_eur"], "50000.00")

    def test_budget_reconciles_all_three_scenarios(self):
        report = self.compare()
        for name, item in report["summary"].items():
            with self.subTest(name=name):
                self.assertEqual(Decimal(item["allocated_additional_budget_eur"])
                                 + Decimal(item["unallocated_budget_eur"]), Decimal("50000"))

    def test_manual_channel_amounts_are_exact(self):
        report = self.compare()
        by_channel = report["summary"]["manual"]["channels"]
        self.assertEqual(by_channel["Paid Search"], "30000.00")
        self.assertEqual(by_channel["Paid Social"], "10000.00")
        self.assertEqual(by_channel["Retail Media"], "10000.00")
        for channel in {"Affiliate", "Programmatic Display", "Online Video"}:
            self.assertEqual(by_channel[channel], "0.00")

    def test_zero_training_extrapolation_in_every_scenario(self):
        report = self.compare()
        for name, item in report["summary"].items():
            with self.subTest(name=name):
                self.assertFalse(item["extrapolation_campaign_ids"])

    def test_rejects_manual_spend_over_shared_budget(self):
        with self.assertRaises(ValueError):
            self.compare(manual={"Paid Search": "30000", "Retail Media": "25000"})

    def test_rejects_manual_spend_over_safe_channel_capacity(self):
        with self.assertRaisesRegex(ValueError, "safe capacity"):
            self.compare(manual={"Paid Search": "40000"})

    def test_rejects_excluded_or_unknown_manual_channel(self):
        with self.assertRaises(ValueError):
            self.compare(manual={"Paid Social": "500"}, channels=["Paid Search"])
        with self.assertRaises(ValueError):
            self.compare(manual={"CRM / Email": "500"}, channels=["Paid Search"])

    def test_rejects_invalid_manual_amounts(self):
        for bad in ("-1", "5.001", "NaN", "Infinity"):
            with self.subTest(bad=bad), self.assertRaises((ValueError, ArithmeticError)):
                self.compare(manual={"Paid Search": bad})

    def test_partial_allocation_reports_remaining_budget(self):
        report = self.compare(manual={"Paid Search": "1000.00"}, budget="50000.00")
        item = report["summary"]["manual"]
        self.assertEqual(item["allocated_additional_budget_eur"], "1000.00")
        self.assertEqual(item["unallocated_budget_eur"], "49000.00")

    def test_qualified_leads_comparison_is_supported(self):
        report = self.compare(objective="qualified_leads")
        self.assertEqual(report["objective"], "qualified_leads")
        for item in report["summary"].values():
            self.assertGreaterEqual(float(item["objective_metric"]), 0)
            self.assertIn("modeled_extra_mqls", item)


if __name__ == "__main__":
    unittest.main()
