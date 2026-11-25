import os
import unittest
from unittest.mock import Mock, patch

from src.flavie_mode import guarded_generate


class FlavieLiveGuardTests(unittest.TestCase):

    def test_demo_mode_never_calls_gemini(self):
        fake_gemini = Mock()

        with patch.dict(
            os.environ, {"FLAVIE_MODE": "demo"}
        ):
            with self.assertRaisesRegex(
                RuntimeError, "disabled in Demo Mode"
            ):
                guarded_generate(
                    "executive_overview",
                    [],
                    fake_gemini,
                )

        fake_gemini.assert_not_called()

    def test_live_mode_allows_gemini(self):
        expected = {
            "summary": "Verified assessment",
            "evidence_ids": ["O1"],
        }

        fake_gemini = Mock(return_value=expected)

        with patch.dict(
            os.environ, {"FLAVIE_MODE": "live"}
        ):
            result = guarded_generate(
                "executive_overview",
                [{"id": "O1", "text": "Verified evidence"}],
                fake_gemini,
            )

        self.assertEqual(result, expected)
        fake_gemini.assert_called_once()


if __name__ == "__main__":
    unittest.main()