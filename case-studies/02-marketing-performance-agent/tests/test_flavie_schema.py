"""Regression checks for Flavie's structured response and grounding guardrails."""
import json
import sys
import types
import unittest
from unittest.mock import patch

from src.flavie_ai import validate_narrative, generate


FACTS = [
    {"id": "O1", "text": "Synthetic paid media spend: €3,108,776.31."},
    {"id": "O2", "text": "Paid Search has the highest indicative contribution."},
]


class NarrativeValidatorTests(unittest.TestCase):
    def test_accepts_longer_executive_assessment(self):
        summary = (
            "Paid media shows uneven performance across channels. "
            "The profitability picture deserves attention even when revenue appears strong. "
            "Review channel objectives and incremental acquisition efficiency before changing budgets. "
        ) * 4
        self.assertGreater(len(summary), 700)
        result = validate_narrative({"summary": summary, "evidence_ids": ["O1", "O2"]}, FACTS)
        self.assertEqual(result["summary"], summary.strip())

    def test_rejects_missing_and_short_summary_with_specific_error(self):
        for value, expected in [(None, "no text summary"), ("Too short", "summary length")]:
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, expected):
                    validate_narrative({"summary": value, "evidence_ids": ["O1"]}, FACTS)

    def test_rejects_unverified_numbers_and_fake_evidence(self):
        with self.assertRaisesRegex(ValueError, "numbers outside"):
            validate_narrative({"summary": "Marketing performance was up by 22% and deserves attention.", "evidence_ids": ["O1"]}, FACTS)
        with self.assertRaisesRegex(ValueError, "non-existent evidence"):
            validate_narrative({"summary": "Marketing performance differs across channels and deserves attention.", "evidence_ids": ["X9"]}, FACTS)

    def test_rejects_causal_claims(self):
        with self.assertRaisesRegex(ValueError, "causal"):
            validate_narrative({"summary": "The campaign caused stronger sales and guarantees better returns.", "evidence_ids": ["O1"]}, FACTS)

    def test_generate_requests_structured_schema(self):
        captured = {}
        class FakeConfig:
            def __init__(self, **kwargs):
                captured["config"] = kwargs

        class FakeClient:
            def __init__(self, **kwargs):
                captured["client"] = kwargs
                self.models = self
            def generate_content(self, **kwargs):
                captured["request"] = kwargs
                return types.SimpleNamespace(text=json.dumps({
                    "summary": "Marketing performance varies across channels; review the observed contribution mix before making investment decisions.",
                    "evidence_ids": ["O1", "O2"],
                }))

        google_mod = types.ModuleType('google')
        google_genai = types.ModuleType('google.genai')
        google_genai.Client = FakeClient
        google_genai.types = types.SimpleNamespace(GenerateContentConfig=FakeConfig)
        google_mod.genai = google_genai

        with patch.dict(sys.modules, {'google': google_mod, 'google.genai': google_genai}), \
             patch.dict('os.environ', {
                 'FLAVIE_VERTEXAI': '1',
                 'GOOGLE_CLOUD_PROJECT': 'signal-investigator-analytics',
                 'GOOGLE_CLOUD_LOCATION': 'global',
                 'FLAVIE_MODEL': 'gemini-3.5-flash',
             }, clear=True):
            result = generate('executive_overview', FACTS)
        self.assertEqual(result['evidence_ids'], ['O1', 'O2'])
        self.assertEqual(captured['client']['location'], 'global')
        self.assertEqual(captured['request']['model'], 'gemini-3.5-flash')
        self.assertEqual(captured['config']['response_mime_type'], 'application/json')
        self.assertIn('summary', captured['config']['response_schema']['required'])
        self.assertEqual(captured['config']['response_schema']['properties']['summary']['type'], 'STRING')


if __name__ == '__main__':
    unittest.main()
