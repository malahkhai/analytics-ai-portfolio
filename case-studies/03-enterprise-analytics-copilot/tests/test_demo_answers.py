import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from demo_answers import FOLLOW_UP, PERSONAS, SOURCES, demo_answer
from sql_evidence import get_acquisition_evidence


class DemoAnswerTests(unittest.TestCase):
    def test_all_stakeholder_examples_replay_and_reference_existing_sources(self):
        for department, persona in PERSONAS.items():
            with self.subTest(department=department):
                answer = demo_answer(persona["question"], [])
                self.assertNotIn("suggest_examples", answer)
                self.assertTrue(answer["content"])
                self.assertTrue(answer["sources"])
                for source in answer["sources"]:
                    self.assertTrue((ROOT / SOURCES[source][1]).is_file())
                self.assertEqual(bool(answer["charts"]), department not in {"Finance", "HR"})

    def test_saved_numeric_walkthroughs_match_the_sql(self):
        rows = {
            row["acquisition_source"]: row
            for row in json.loads(get_acquisition_evidence())["rows"]
        }
        scenarios = {
            "Sales": ("closed_deals", "lead_to_win_rate_pct"),
            "Marketing": ("closed_deals", "lead_to_win_rate_pct"),
            "Operations": ("sellers_with_post_win_orders",),
            "Customer Experience": ("delivered_item_value_after_win_brl",),
        }
        for department, metrics in scenarios.items():
            sources = ["organic_search", "paid_search"]
            if department in {"Marketing", "Operations"}:
                sources.append("unknown")
            answer = demo_answer(PERSONAS[department]["question"], [])["content"]
            for source in sources:
                for metric in metrics:
                    value = rows[source][metric]
                    expected = f"{value:,}" if isinstance(value, int) else f"{float(value):,.2f}"
                    self.assertIn(expected, answer)

    def test_saved_follow_up_only_resolves_a_relative_reference_in_sales_context(self):
        relative = "How many qualified leads did the second channel have?"
        self.assertIn("1,586", demo_answer(FOLLOW_UP, [])["content"])
        self.assertIn("1,586", demo_answer(relative, [PERSONAS["Sales"]["question"]])["content"])
        self.assertTrue(demo_answer(relative, [PERSONAS["Marketing"]["question"]])["suggest_examples"])
        self.assertTrue(demo_answer("Forecast next year's sales", [])["suggest_examples"])


if __name__ == "__main__":
    unittest.main()
