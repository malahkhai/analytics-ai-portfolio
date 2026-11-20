import json
import unittest
from zipfile import ZipFile
from io import BytesIO
from xml.etree import ElementTree as ET

from src.streamlit_budget_adapter import channel_history, campaign_history, load_inputs
from src.dashboard_reporting import (
    scenario_bundle, scenario_rows, scenario_channel_rows,
    recommendation_evidence, overview_evidence, campaign_evidence,
    validate_manual_scenarios,
)
from src.scenario_excel import scenario_excel_bytes
from src.flavie_ai import validate_narrative


class DashboardV02Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_inputs()
        cls.plan = [
            {"name": "Scenario A - Acquisition", "allocations": {"Paid Search": 30000, "Paid Social": 10000, "Retail Media": 10000}},
            {"name": "Scenario B - Cautious", "allocations": {"Paid Search": 20000, "Retail Media": 10000}},
        ]
        cls.bundle = scenario_bundle(cls.data, 50000,
                                    ["Paid Search", "Paid Social", "Retail Media"],
                                    "qualified_leads", cls.plan)

    def test_campaign_selection_all_channels(self):
        history = channel_history(self.data)
        self.assertEqual(len(history), 6)
        for channel in [r["Channel"] for r in history]:
            campaigns = campaign_history(self.data, channel)
            self.assertEqual(len(campaigns), 5)
            self.assertAlmostEqual(sum(c["Indicative contribution (€)"] for c in campaigns),
                                   next(r["Indicative contribution (€)"] for r in history if r["Channel"] == channel), places=2)

    def test_known_paid_social_contribution(self):
        campaigns = campaign_history(self.data, "Paid Social")
        self.assertAlmostEqual(sum(r["Indicative contribution (€)"] for r in campaigns), -111112.24, places=2)
        self.assertEqual(len([r for r in campaigns if r["Indicative contribution (€)"] < 0]), 2)

    def test_two_named_scenarios_and_shared_outputs(self):
        rows = scenario_rows(self.bundle)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[2]["Scenario"], "Scenario A - Acquisition")
        self.assertEqual(rows[3]["Scenario"], "Scenario B - Cautious")
        self.assertAlmostEqual(rows[1]["Indicative contribution (€)"], 4226.92, places=2)
        self.assertAlmostEqual(rows[0]["Projected MQLs"], 118.01, places=2)
        self.assertEqual(self.bundle["planning_period_days"], 30)

    def test_channel_results_and_campaign_objective_evidence(self):
        rows = scenario_channel_rows(self.bundle, "Flavie model recommendation")
        self.assertEqual(len(rows), 3)
        self.assertAlmostEqual(sum(r["Additional budget (€)"] for r in rows), 50000, places=2)
        facts = recommendation_evidence(self.bundle)
        self.assertTrue(any("objective Leads" in item["text"] or "objective Sales" in item["text"]
                            for item in facts))
        self.assertTrue(any("Paid Search" in item["text"] for item in facts))

    def test_three_scenarios_supported(self):
        a = self.plan + [{"name": "Scenario C", "allocations": {"Paid Social": 5000}}]
        validate_manual_scenarios(50000, ["Paid Search","Paid Social","Retail Media"], a)

    def test_reject_duplicate_or_overspend(self):
        with self.assertRaises(ValueError):
            validate_manual_scenarios(50000, ["Paid Search","Paid Social"], [
                {"name":"Same", "allocations":{"Paid Search":100}},
                {"name":"same", "allocations":{"Paid Social":100}},
            ])
        with self.assertRaises(ValueError):
            validate_manual_scenarios(50000, ["Paid Search"], [
                {"name":"Too high", "allocations":{"Paid Search":60000}},
            ])

    def test_excluded_channel_rejected(self):
        with self.assertRaises(ValueError):
            validate_manual_scenarios(50000, ["Paid Search"], [
                {"name":"Invalid", "allocations":{"Paid Social":1000}},
            ])

    def test_xlsx_is_valid_ooxml_with_four_sheets(self):
        out = scenario_excel_bytes(self.bundle)
        with ZipFile(BytesIO(out)) as z:
            self.assertIsNone(z.testzip())
            names = z.namelist()
            self.assertIn("xl/worksheets/sheet4.xml", names)
            self.assertIn("xl/styles.xml", names)
            w = ET.fromstring(z.read("xl/workbook.xml"))
            sheets = [s.attrib["name"] for s in w.findall("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheets/{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheet")]
            self.assertEqual(sheets, ["Scenario Summary", "Channel Results", "Manual Inputs", "Assumptions"])

    def test_flavie_narrative_grounding(self):
        facts = overview_evidence(channel_history(self.data))
        good = {"summary": "The portfolio has uneven contribution across channels; awareness measurement deserves careful interpretation.", "evidence_ids": ["O4", "O5"]}
        self.assertEqual(validate_narrative(good, facts)["evidence_ids"], ["O4", "O5"])
        for bad in [
            {"summary": "Revenue grew by 22% and proves lift.", "evidence_ids": ["O4"]},
            {"summary": "The portfolio has uneven contribution across channels.", "evidence_ids": ["no_such_fact"]},
        ]:
            with self.assertRaises(ValueError):
                validate_narrative(bad, facts)

    def test_investigation_facts_come_from_data(self):
        facts = campaign_evidence(campaign_history(self.data, "Paid Social"), "Paid Social")
        self.assertTrue(any("C010" in f["text"] for f in facts))
        self.assertTrue(any("111,112.24" in f["text"] for f in facts))


if __name__ == "__main__":
    unittest.main()
