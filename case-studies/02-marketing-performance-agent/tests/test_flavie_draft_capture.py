
"""Verify Gemini drafts are captured before validation rejects them.

All Gemini responses are mocked. No real API requests are made.
"""

import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from google import genai

from src.flavie_ai import generate


class FlavieDraftCaptureTests(unittest.TestCase):

    def test_rejected_narrative_is_captured_before_validation(self):
        evidence = [
            {
                "id": "O1",
                "text": (
                    "Synthetic paid media spend: €3,108,776.31."
                ),
            }
        ]

        # Deliberately invent a number absent from the evidence.
        invalid_payload = {
            "summary": (
                "The reported marketing contribution is "
                "€999,999.99. This figure is not supported "
                "by the verified historical evidence and "
                "requires investigation before publication."
            ),
            "evidence_ids": ["O1"],
        }

        raw_response = json.dumps(invalid_payload)

        # Simulate a completed Gemini response.
        fake_response = SimpleNamespace(
            text=raw_response,
            candidates=[
                SimpleNamespace(
                    finish_reason=SimpleNamespace(value="STOP")
                )
            ],
        )

        fake_client = SimpleNamespace(
            models=SimpleNamespace(
                generate_content=Mock(return_value=fake_response)
            )
        )

        captured_drafts = []

        def capture_draft(raw_text, finish_reason):
            captured_drafts.append({
                "raw_response": raw_text,
                "finish_reason": finish_reason,
            })

        # Patch the SDK so no real network request occurs.
        with (
            patch("src.flavie_ai.configured", return_value=True),
            patch.object(genai, "Client", return_value=fake_client),
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-only-key"},
                clear=False,
            ),
        ):
            with self.assertRaisesRegex(
                ValueError,
                "Unsupported numerical claim",
            ):
                generate(
                    "executive_overview",
                    evidence,
                    draft_callback=capture_draft,
                )

        # The raw draft must survive the validation failure.
        self.assertEqual(len(captured_drafts), 1)

        self.assertEqual(
            captured_drafts[0]["raw_response"],
            raw_response,
        )

        self.assertEqual(
            captured_drafts[0]["finish_reason"],
            "STOP",
        )

        fake_client.models.generate_content.assert_called_once()


if __name__ == "__main__":
    unittest.main()
