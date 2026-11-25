import json
import unittest
from decimal import Decimal
from zipfile import ZipFile
from io import BytesIO
from xml.etree import ElementTree as ET

from src.streamlit_budget_adapter import channel_history, campaign_history, load_inputs
from src.dashboard_reporting import (
    scenario_bundle, scenario_rows, scenario_channel_rows,
    recommendation_evidence, overview_evidence, campaign_evidence,
    allocation_status, validate_manual_scenarios,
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
        benchmark = rows[1]
        self.assertEqual(benchmark["Scenario"], "Continue the current mix")
        self.assertEqual(benchmark["Indicative contribution (€)"], 4690.24)
        self.assertEqual(benchmark["Versus current mix (€)"], 0)
        self.assertEqual({r["Channel"]: r["Additional budget (€)"]
                          for r in scenario_channel_rows(self.bundle, "current_mix")},
                         {"Paid Search": 14607.09, "Paid Social": 21863.31, "Retail Media": 13529.60})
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

    def test_current_mix_keeps_capacity_overflow_unallocated(self):
        channels = ["Paid Search", "Paid Social", "Retail Media"]
        bundle = scenario_bundle(self.data, 150000, channels, "contribution", self.plan)
        current_mix = bundle["current_mix"]
        self.assertEqual(current_mix["allocated_additional_budget_eur"], "118022.36")
        self.assertEqual(current_mix["unallocated_budget_eur"], "31977.64")
        self.assertEqual(current_mix["channels"]["Affiliate"], "0.00")
        self.assertEqual(current_mix["extrapolation_campaign_ids"], [])

    def test_manual_plan_can_share_benchmark_name_without_overwriting_it(self):
        channels = ["Paid Search", "Paid Social", "Retail Media"]
        plan = {**self.plan[0], "slot": 3, "name": "Continue the current mix"}
        bundle = scenario_bundle(self.data, 50000, channels, "contribution", [plan])
        baseline = scenario_channel_rows(bundle, "current_mix")
        stakeholder = scenario_channel_rows(bundle, "manual_3")
        self.assertEqual(baseline[0]["Additional budget (€)"], 14607.09)
        self.assertEqual(stakeholder[0]["Additional budget (€)"], 30000)
        with ZipFile(BytesIO(scenario_excel_bytes(bundle))) as export:
            rows = export.read("xl/worksheets/sheet2.xml").decode()
        self.assertIn("14607.09", rows)
        self.assertIn("30000", rows)

    def test_editor_uses_exact_cents_for_capacity_and_shared_budget(self):
        capacity = Decimal("45559.51")
        self.assertEqual(allocation_status({"Online Video": 45559.51}, 50000,
                                         {"Online Video": capacity}), (Decimal("4440.49"), {}))
        allocations = {"Paid Search": 390.72, "Paid Social": 36831.16, "Retail Media": 12778.12}
        remaining, excess = allocation_status(
            allocations, 50000, dict.fromkeys(allocations, Decimal("40000")))
        self.assertEqual(remaining, Decimal("0"))
        self.assertEqual(excess, {})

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
