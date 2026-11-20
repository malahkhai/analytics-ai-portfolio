import unittest
from decimal import Decimal
from pathlib import Path

from src.budget_response_model import build_report, read_rows
from src.budget_scenarios import simulate, _allocate_proportionally

ROOT = Path(__file__).resolve().parents[1]


class BudgetScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = ROOT / "data"
        cls.campaigns = read_rows(d / "campaigns.csv")
        cls.daily = read_rows(d / "campaign_daily.csv")
        cls.crm_leads = read_rows(d / "crm_leads.csv")
        cls.crm_opps = read_rows(d / "crm_opportunities.csv")
        cls.fit = build_report(cls.daily, cls.crm_leads, cls.crm_opps)

    def run_scenario(self, amount="50000.00", channels=None):
        return simulate(self.campaigns, self.daily, self.crm_leads,
                        self.crm_opps, self.fit, amount, channels)

    def test_requested_budget_allocated_exactly(self):
        report = self.run_scenario(channels=["Paid Search", "Paid Social", "Retail Media"])
        self.assertEqual(report["requested_additional_budget_eur"], "50000.00")
        self.assertEqual(report["allocated_additional_budget_eur"], "50000.00")
        self.assertEqual(report["unallocated_budget_eur"], "0.00")
        self.assertEqual(sum((Decimal(r["additional_budget_eur"])
                              for r in report["campaign_scenarios"]), Decimal("0")),
                         Decimal("50000.00"))

    def test_excluded_channels_receive_no_budget_or_response(self):
        report = self.run_scenario(channels=["Paid Search", "Retail Media"])
        for r in report["campaign_scenarios"]:
            if r["channel"] not in ("Paid Search", "Retail Media"):
                self.assertEqual(r["additional_budget_eur"], "0.00")
                self.assertEqual(r["modeled_extra_purchases"], 0)
                self.assertEqual(r["modeled_extra_marketing_leads"], 0)
                self.assertEqual(r["modeled_incremental_indicative_contribution_eur"], "0.00")

    def test_campaign_ceiling_respected(self):
        report = self.run_scenario("250000.00", ["Paid Social"])
        self.assertGreater(Decimal(report["unallocated_budget_eur"]), 0)
        self.assertEqual(Decimal(report["allocated_additional_budget_eur"])
                         + Decimal(report["unallocated_budget_eur"]), Decimal("250000.00"))
        for r in report["campaign_scenarios"]:
            self.assertLessEqual(Decimal(r["additional_budget_eur"]), Decimal(r["headroom_eur"]))

    def test_zero_budget_has_zero_impact(self):
        report = self.run_scenario("0.00", ["Paid Social"])
        self.assertEqual(report["modeled_extra_ecommerce_revenue_eur"], "0.00")
        self.assertEqual(report["modeled_eventual_crm_won_revenue_eur"], "0.00")
        self.assertEqual(report["modeled_incremental_indicative_contribution_eur"], "0.00")

    def test_more_budget_produces_more_modeled_sales_but_not_guaranteed_profit(self):
        low = self.run_scenario("10000.00", ["Paid Search", "Retail Media"])
        high = self.run_scenario("50000.00", ["Paid Search", "Retail Media"])
        self.assertGreater(Decimal(high["modeled_extra_ecommerce_revenue_eur"]),
                           Decimal(low["modeled_extra_ecommerce_revenue_eur"]))
        self.assertGreater(Decimal(high["modeled_eventual_crm_won_revenue_eur"]),
                           Decimal(low["modeled_eventual_crm_won_revenue_eur"]))

    def test_invalid_selection_and_budget_rejected(self):
        for channels in ([], ["Paid Search", "Paid Search"], ["CRM / Email"]):
            with self.assertRaises(ValueError):
                self.run_scenario("50000.00", channels)
        for amount in ("-1", "NaN", "10.003"):
            with self.assertRaises(ValueError):
                self.run_scenario(amount, ["Paid Search"])

    def test_cent_rounding_is_deterministic(self):
        capacities = {"C01": Decimal("1.00"), "C02": Decimal("1.00"), "C03": Decimal("1.00")}
        self.assertEqual(_allocate_proportionally(capacities, Decimal("1.00")),
                         {"C01": Decimal("0.34"), "C02": Decimal("0.33"), "C03": Decimal("0.33")})

    def test_crm_and_ecommerce_revenue_remain_distinct(self):
        report = self.run_scenario("50000.00", ["Paid Search", "Paid Social", "Retail Media"])
        self.assertEqual(sum((Decimal(r["modeled_extra_ecommerce_revenue_eur"])
                              for r in report["campaign_scenarios"]), Decimal("0")),
                         Decimal(report["modeled_extra_ecommerce_revenue_eur"]))
        self.assertEqual(sum((Decimal(r["modeled_eventual_crm_won_revenue_eur"])
                              for r in report["campaign_scenarios"]), Decimal("0")),
                         Decimal(report["modeled_eventual_crm_won_revenue_eur"]))
        self.assertIn("NOT 30-day", " ".join(report["limitations"]))


if __name__ == "__main__":
    unittest.main()
