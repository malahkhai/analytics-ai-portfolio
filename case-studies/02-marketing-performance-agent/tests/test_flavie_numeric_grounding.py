import unittest

from src.flavie_grounding import validate_grounded_narrative
from src.flavie_ai import validate_narrative
from src.dashboard_reporting import overview_evidence, campaign_evidence, recommendation_evidence


class FlavieNumericalGroundingTests(unittest.TestCase):
    def setUp(self):
        self.facts = [
            {"id": "O1", "text": "Spend was €3,108,776.31."},
            {"id": "O2", "text": "Indicative contribution was €599,178.13."},
            {"id": "O3", "text": "Campaign C005 contributed €273,315.14 across 5 campaigns."},
        ]

    def validate(self, summary, ids=("O1", "O2")):
        return validate_narrative({"summary": summary, "evidence_ids": list(ids)}, self.facts)

    def test_exact_verified_euro_values_allowed(self):
        s = "Synthetic paid media spend was €3,108,776.31 and indicative contribution €599,178.13."
        self.assertEqual(self.validate(s)["summary"], s)

    def test_unsupported_euro_amount_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported numerical claim"):
            self.validate("Paid media spend was €3,108,776.30 and contribution €599,178.13.")

    def test_unsupported_rounding_rejected(self):
        with self.assertRaises(ValueError):
            self.validate("Paid media spend was €3.1M and contribution €599,178.13.")

    def test_numbers_must_be_in_cited_records(self):
        with self.assertRaises(ValueError):
            self.validate("The portfolio spent €3,108,776.31 with contribution €599,178.13.", ("O1",))

    def test_campaign_codes_must_exist_in_cited_evidence(self):
        s = "The standout campaign C005 contributed €273,315.14 out of 5 campaigns."
        self.assertEqual(self.validate(s, ("O3",))["summary"], s)
        with self.assertRaisesRegex(ValueError, "Unsupported campaign reference"):
            self.validate("Campaign C999 contributed €273,315.14 out of 5 campaigns.", ("O3",))

    def test_invented_percent_and_claim_rejected(self):
        with self.assertRaises(ValueError):
            self.validate("Contribution rose 39%, which guarantees improved profitability for the portfolio.")

    def test_invalid_evidence_ids_and_payloads(self):
        for payload in (
            {"summary": "The portfolio showed different channel outcomes.", "evidence_ids": ["O99"]},
            {"summary": "The portfolio showed different channel outcomes.", "evidence_ids": []},
            {"summary": "The portfolio showed different channel outcomes.", "evidence_ids": ["O1", "O1"]},
            {"summary": ["Not a summary"], "evidence_ids": ["O1"]},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_grounded_narrative(payload, self.facts)

    def test_existing_numbers_free_summary_remains_valid(self):
        summary = "Search appears commercially stronger, while video awareness effects require further measurement."
        self.assertEqual(self.validate(summary, ("O1",))["summary"], summary)


if __name__ == "__main__":
    unittest.main()
