import unittest
from decimal import Decimal
from pathlib import Path

from src.budget_response_model import build_report, read_rows
from src.budget_optimizer import OBJECTIVES, optimize
from src.budget_scenarios import simulate

ROOT = Path(__file__).resolve().parents[1]


class BudgetOptimizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = ROOT / "data"
        cls.campaigns = read_rows(data / "campaigns.csv")
        cls.daily = read_rows(data / "campaign_daily.csv")
        cls.leads = read_rows(data / "crm_leads.csv")
        cls.opportunities = read_rows(data / "crm_opportunities.csv")
        cls.calibration = build_report(cls.daily, cls.leads, cls.opportunities)

    def plan(self, budget="50000.00", channels=None, objective="contribution", step="100.00"):
        return optimize(self.campaigns, self.daily, self.leads,
                        self.opportunities, self.calibration,
                        budget, channels, objective, step)

    def test_optimizer_respects_requested_total_and_ceiling(self):
        r = self.plan()
        allocated = sum(Decimal(c["additional_budget_eur"]) for c in r["campaign_scenarios"])
        self.assertEqual(allocated, Decimal("50000.00"))
        self.assertEqual(r["unallocated_budget_eur"], "0.00")
        for c in r["campaign_scenarios"]:
            self.assertLessEqual(Decimal(c["additional_budget_eur"]),
                                 Decimal(c["headroom_eur"]))

    def test_recommendations_do_not_extrapolate_training_spend(self):
        r = self.plan()
        self.assertEqual(r["extrapolation_campaign_ids"], [])
        self.assertEqual(r["training_spend_extrapolation_policy"],
                         "blocked_by_default_for_optimizer")

    def test_optimized_contribution_improves_over_capacity_allocation(self):
        r = self.plan()
        comparison = simulate(self.campaigns, self.daily, self.leads,
                              self.opportunities, self.calibration, "50000.00")
        self.assertGreater(Decimal(r["modeled_incremental_indicative_contribution_eur"]),
                           Decimal(comparison["modeled_incremental_indicative_contribution_eur"]))

    def test_excluded_channels_receive_zero(self):
        r = self.plan(channels=["Paid Search", "Retail Media"])
        for item in r["channel_scenarios"]:
            if item["channel"] not in ("Paid Search", "Retail Media"):
                self.assertEqual(item["additional_budget_eur"], "0.00")

    def test_qualified_leads_uses_different_allocation(self):
        contribution = self.plan(objective="contribution")
        leads = self.plan(objective="qualified_leads")
        c1 = [r["additional_budget_eur"] for r in contribution["campaign_scenarios"]]
        c2 = [r["additional_budget_eur"] for r in leads["campaign_scenarios"]]
        self.assertNotEqual(c1, c2)
        self.assertEqual(leads["optimization_objective"], "qualified_leads")

    def test_other_objectives_run(self):
        for objective in ("revenue", "purchases"):
            with self.subTest(objective=objective):
                r = self.plan(budget="2000.00", objective=objective)
                self.assertEqual(r["optimization_objective"], objective)
                self.assertEqual(r["requested_additional_budget_eur"], "2000.00")
                self.assertEqual(r["extrapolation_campaign_ids"], [])

    def test_unspent_money_is_reported_when_eligible_capacity_runs_out(self):
        r = self.plan("250000.00", ["Paid Social"])
        self.assertGreater(Decimal(r["unallocated_budget_eur"]), 0)
        self.assertEqual(Decimal(r["allocated_additional_budget_eur"])
                         + Decimal(r["unallocated_budget_eur"]), Decimal("250000.00"))

    def test_zero_budget_has_zero_impact(self):
        r = self.plan(budget="0.00")
        self.assertEqual(r["allocated_additional_budget_eur"], "0.00")
        self.assertEqual(r["modeled_incremental_indicative_contribution_eur"], "0.00")

    def test_invalid_parameters_are_rejected(self):
        for objective in ("sales", "invalid", "", None):
            with self.subTest(objective=objective), self.assertRaises(ValueError):
                self.plan(objective=objective)
        for step in ("0", "0.50", "NaN"):
            with self.subTest(step=step), self.assertRaises((ValueError, ArithmeticError)):
                self.plan(step=step)
        with self.assertRaises(ValueError):
            self.plan(channels=["CRM / Email"])

    def test_explicit_campaign_allocations_are_validated_by_simulator(self):
        baseline = self.plan(budget="1000.00", channels=["Paid Search"])
        by_id = {r["campaign_id"]: r for r in baseline["campaign_scenarios"]}
        some_id = next(c["campaign_id"] for c in self.campaigns if c["channel"] == "Paid Search")
        kwargs = (self.campaigns, self.daily, self.leads, self.opportunities,
                  self.calibration, "1000.00", ["Paid Search"])
        with self.assertRaises(ValueError):
            simulate(*kwargs, campaign_allocations_eur={some_id: "1000.01"})
        with self.assertRaises(ValueError):
            simulate(*kwargs, campaign_allocations_eur={some_id: "-10.00"})
        with self.assertRaises(ValueError):
            simulate(*kwargs, campaign_allocations_eur={"C999": "10.00"})
        with self.assertRaises(ValueError):
            simulate(*kwargs, campaign_allocations_eur={"C006": "1.00"})
        self.assertGreater(Decimal(by_id[some_id]["headroom_eur"]), 0)


if __name__ == "__main__":
    unittest.main()
