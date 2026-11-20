"""Validation of synthetic CRM capture, funnel, joins and commercial measures."""
import csv
import hashlib
import tempfile
import unittest
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from src.generate_data import generate
from src.generate_crm import CRM_AS_OF_DATE, OPEN_STAGE_PROBABILITY


def csv_rows(directory, name):
    with (directory / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


class CRMIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.temp.name)
        generate(cls.path)
        cls.campaigns = csv_rows(cls.path, "campaigns.csv")
        cls.daily = csv_rows(cls.path, "campaign_daily.csv")
        cls.leads = csv_rows(cls.path, "crm_leads.csv")
        cls.opportunities = csv_rows(cls.path, "crm_opportunities.csv")
        cls.campaign_by_id = {r["campaign_id"]: r for r in cls.campaigns}
        cls.daily_by_key = {(r["date"], r["campaign_id"]): r for r in cls.daily}
        cls.lead_by_id = {r["lead_id"]: r for r in cls.leads}
        cls.opp_by_id = {r["opportunity_id"]: r for r in cls.opportunities}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_crm_sizes_are_realistic_and_unique(self):
        self.assertGreaterEqual(len(self.leads), 3500)
        self.assertLessEqual(len(self.leads), 6000)
        self.assertGreater(len(self.opportunities), 400)
        self.assertLess(len(self.opportunities), len(self.leads))
        self.assertEqual(len(self.lead_by_id), len(self.leads))
        self.assertEqual(len(self.opp_by_id), len(self.opportunities))
        self.assertTrue(all(r["lead_id"].startswith("L") for r in self.leads))
        self.assertTrue(all(r["opportunity_id"].startswith("O") for r in self.opportunities))

    def test_crm_capture_reconciles_exactly_to_daily_counts(self):
        by_day = Counter((r["acquired_date"], r["campaign_id"]) for r in self.leads)
        self.assertEqual(sum(int(r["crm_captured_leads"]) for r in self.daily), len(self.leads))
        total_marketing_leads = sum(int(r["leads"]) for r in self.daily)
        self.assertGreater(total_marketing_leads, len(self.leads))
        for key, daily in self.daily_by_key.items():
            self.assertEqual(by_day[key], int(daily["crm_captured_leads"]))
            self.assertLessEqual(int(daily["crm_captured_leads"]), int(daily["leads"]))

    def test_lead_foreign_keys_and_descriptors(self):
        for lead in self.leads:
            self.assertIn(lead["campaign_id"], self.campaign_by_id)
            day = self.daily_by_key[(lead["acquired_date"], lead["campaign_id"])]
            for col in ("channel", "market", "objective", "product_category"):
                self.assertEqual(lead[col], day[col])
            self.assertEqual(lead["lead_type"], "Synthetic B2B bulk-order inquiry")
            self.assertIn(lead["lifecycle_stage"],
                          {"Nurture", "Disqualified", "MQL", "SQL", "Opportunity"})
            self.assertTrue(1 <= int(lead["qualification_score"]) <= 99)

    def test_qualification_dates_and_stages_are_consistent(self):
        for lead in self.leads:
            acquired = date.fromisoformat(lead["acquired_date"])
            if lead["lifecycle_stage"] in {"Nurture", "Disqualified"}:
                self.assertEqual(lead["mql_date"], "")
                self.assertEqual(lead["sql_date"], "")
            else:
                mql = date.fromisoformat(lead["mql_date"])
                self.assertGreaterEqual(mql, acquired)
                if lead["lifecycle_stage"] in {"SQL", "Opportunity"}:
                    sql = date.fromisoformat(lead["sql_date"])
                    self.assertGreater(sql, mql)
                else:
                    self.assertEqual(lead["sql_date"], "")
            self.assertEqual(bool(lead["opportunity_id"]), lead["lifecycle_stage"] == "Opportunity")

    def test_opportunities_join_to_their_own_leads(self):
        lead_ids_with_opportunity = {r["lead_id"] for r in self.leads if r["opportunity_id"]}
        opp_lead_ids = {r["lead_id"] for r in self.opportunities}
        self.assertEqual(lead_ids_with_opportunity, opp_lead_ids)
        self.assertEqual(len(opp_lead_ids), len(self.opportunities))
        for opp in self.opportunities:
            lead = self.lead_by_id[opp["lead_id"]]
            self.assertEqual(lead["opportunity_id"], opp["opportunity_id"])
            for col in ("campaign_id", "channel", "objective", "market", "product_category"):
                self.assertEqual(opp[col], lead[col])
            self.assertGreater(date.fromisoformat(opp["created_date"]),
                               date.fromisoformat(lead["sql_date"]))
            self.assertGreater(date.fromisoformat(opp["expected_close_date"]),
                               date.fromisoformat(opp["created_date"]))
            self.assertEqual(date.fromisoformat(opp["snapshot_as_of_date"]), CRM_AS_OF_DATE)

    def test_stage_probabilities_and_sales_amounts_reconcile(self):
        for opp in self.opportunities:
            stage = opp["stage"]
            amount = Decimal(opp["opportunity_amount_eur"])
            revenue = Decimal(opp["closed_won_revenue_eur"])
            profit = Decimal(opp["booked_gross_profit_eur"])
            pipeline = Decimal(opp["weighted_open_pipeline_eur"])
            probability = Decimal(opp["stage_probability"])
            self.assertGreater(amount, 0)
            if stage == "Closed Won":
                self.assertEqual(revenue, amount)
                self.assertEqual(pipeline, 0)
                self.assertEqual(probability, 1)
                self.assertEqual(opp["lost_reason"], "")
                margin = Decimal(self.campaign_by_id[opp["campaign_id"]]["gross_margin_rate"])
                self.assertEqual(profit, (amount * margin).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            elif stage == "Closed Lost":
                self.assertEqual(revenue, 0)
                self.assertEqual(profit, 0)
                self.assertEqual(pipeline, 0)
                self.assertEqual(probability, 0)
                self.assertNotEqual(opp["lost_reason"], "")
            else:
                self.assertIn(stage, OPEN_STAGE_PROBABILITY)
                self.assertEqual(revenue, 0)
                self.assertEqual(profit, 0)
                self.assertEqual(opp["lost_reason"], "")
                self.assertEqual(probability, Decimal(str(OPEN_STAGE_PROBABILITY[stage])))
                self.assertEqual(pipeline, (amount * probability).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            if stage.startswith("Closed"):
                self.assertLessEqual(date.fromisoformat(opp["actual_close_date"]), CRM_AS_OF_DATE)
            else:
                self.assertEqual(opp["actual_close_date"], "")
                self.assertGreater(date.fromisoformat(opp["expected_close_date"]), CRM_AS_OF_DATE)

    def test_crm_has_both_won_lost_and_open_deals(self):
        stages = Counter(r["stage"] for r in self.opportunities)
        self.assertGreater(stages["Closed Won"], 0)
        self.assertGreater(stages["Closed Lost"], 0)
        self.assertGreater(sum(stages[s] for s in OPEN_STAGE_PROBABILITY), 0)

    def test_crm_and_ecommerce_revenue_have_separate_columns(self):
        self.assertTrue(all("closed_won_revenue_eur" not in x for x in self.daily))
        self.assertTrue(all("attributed_revenue_eur" not in x for x in self.opportunities))
        # The amounts are different streams, not additive marketing revenue.
        self.assertGreater(sum(Decimal(x["attributed_revenue_eur"]) for x in self.daily), 0)
        self.assertGreater(sum(Decimal(x["closed_won_revenue_eur"]) for x in self.opportunities), 0)

    def test_four_files_reproduce_from_same_seeds(self):
        with tempfile.TemporaryDirectory() as second:
            path = Path(second)
            generate(path)
            for name in ("campaigns.csv", "campaign_daily.csv", "crm_leads.csv", "crm_opportunities.csv"):
                sha1 = hashlib.sha256((self.path / name).read_bytes()).digest()
                sha2 = hashlib.sha256((path / name).read_bytes()).digest()
                self.assertEqual(sha1, sha2, name)


if __name__ == "__main__":
    unittest.main()
