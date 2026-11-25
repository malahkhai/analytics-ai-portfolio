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

    def test_rejects_ambiguous_unicode_financial_signs(self):
        evidence = [
            {
                "id": "I1",
                "text": (
                    "Paid Social indicative contribution "
                    "€-111,112.24."
                ),
            },
            {
                "id": "I2",
                "text": (
                    "C008 (Leads) indicative contribution "
                    "€157,766.47."
                ),
            },
        ]

        # These forms are ambiguous or misleading.
        invalid_amounts = [
            "—111,112.24",
            "—157,766.47",
            "—-111,112.24",
            "−157,766.47",
            "–157,766.47",
        ]

        for amount in invalid_amounts:
            with self.subTest(amount=amount):
                with self.assertRaisesRegex(
                    ValueError,
                    "ambiguous Unicode numeric sign",
                ):
                    validate_narrative(
                        {
                            "summary": (
                                f"Paid Social campaign contribution "
                                f"was reported as {amount}. "
                                "Further validation is required "
                                "before changing investment."
                            ),
                            "evidence_ids": ["I1", "I2"],
                        },
                        evidence,
                    )

        # Properly signed amounts must still pass.
        valid_amounts = [
            "€-111,112.24",
            "€157,766.47",
        ]

        for amount in valid_amounts:
            with self.subTest(valid_amount=amount):
                result = validate_narrative(
                    {
                        "summary": (
                            f"The verified indicative contribution "
                            f"is {amount}. Further investigation "
                            "is appropriate before budget changes."
                        ),
                        "evidence_ids": ["I1", "I2"],
                    },
                    evidence,
                )
                self.assertIn(amount, result["summary"])
    def test_rejects_negated_causal_word_with_diagnostic(self):
        payload = {
            "summary": (
                "These historical observations do not prove "
                "an incremental effect. Further validation "
                "would be required before changing investment."
            ),
            "evidence_ids": ["O1"],
        }

        with self.assertRaisesRegex(
            ValueError,
            r"blocked term: prove",
        ):
            validate_narrative(payload, FACTS)

    def test_negative_financial_sign_is_preserved(self):
        evidence = [
            {
                "id": "I1",
                "text": (
                    "Paid Social indicative contribution "
                    "is €-111,112.24."
                ),
            }
        ]

        # Signed amounts must be accepted.
        for amount in ["€-111,112.24", "-111,112.24"]:
            with self.subTest(amount=amount):
                result = validate_narrative(
                    {
                        "summary": (
                            f"Paid Social indicative contribution is {amount}. "
                            "The historical campaign mix requires further "
                            "investigation before budget decisions."
                        ),
                        "evidence_ids": ["I1"],
                    },
                    evidence,
                )
                self.assertIn(amount, result["summary"])

        # Removing the negative sign must be rejected.
        for amount in ["€111,112.24", "111,112.24"]:
            with self.subTest(unsigned_amount=amount):
                with self.assertRaisesRegex(
                    ValueError, "Unsupported numerical claim"
                ):
                    validate_narrative(
                        {
                            "summary": (
                                f"Paid Social indicative contribution is {amount}. "
                                "Further validation is required before "
                                "changing investment."
                            ),
                            "evidence_ids": ["I1"],
                        },
                        evidence,
                    )
    def test_accepts_exact_cited_amount_without_currency_symbol(self):
        payload = {
            "summary": (
                "Synthetic paid media spend amounted to "
                "3,108,776.31. This is a historical figure "
                "and does not establish incremental returns. "
                "Further validation is required before "
                "changing marketing investment."
            ),
            "evidence_ids": ["O1"],
        }

        result = validate_narrative(payload, FACTS)

        self.assertIn("3,108,776.31", result["summary"])

    def test_rejects_uncited_or_changed_currency_amounts(self):
        base_summary = (
            "The recorded marketing spend was {}. "
            "This historical observation requires further "
            "investigation before investment decisions."
        )

        cases = [
            ("3,108,776.31", ["O2"]),
            ("€3,108,777.00", ["O1"]),
            ("$3,108,776.31", ["O1"]),
        ]

        for amount, evidence_ids in cases:
            with self.subTest(amount=amount, ids=evidence_ids):
                with self.assertRaisesRegex(
                    ValueError, "numbers outside cited evidence"
                ):
                    validate_narrative(
                        {
                            "summary": base_summary.format(amount),
                            "evidence_ids": evidence_ids,
                        },
                        FACTS,
                    )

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
        google_genai.types = types.SimpleNamespace(
        GenerateContentConfig=FakeConfig,
            ThinkingConfig=lambda **kwargs: types.SimpleNamespace(**kwargs),
            ThinkingLevel=types.SimpleNamespace(
                LOW="LOW",
                MINIMAL="MINIMAL"),
        )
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
        self.assertEqual(captured["config"]["temperature"], 0.3)
        self.assertEqual(captured["config"]["max_output_tokens"], 4096)
        self.assertEqual(
            captured["config"]["thinking_config"].thinking_level,
            "MINIMAL",
        )

    def test_rejects_negated_causal_word_with_diagnostic(self):
        payload = {
            "summary": (
                "These historical observations do not prove "
                "an incremental effect. Further validation "
                "would be required before changing investment."
            ),
            "evidence_ids": ["O1"],
        }

        with self.assertRaisesRegex(
            ValueError,
            r"blocked term: prove",
        ):
            validate_narrative(payload, FACTS)

if __name__ == '__main__':
    unittest.main()
