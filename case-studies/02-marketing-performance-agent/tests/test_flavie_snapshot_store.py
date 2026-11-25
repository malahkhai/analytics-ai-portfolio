
"""Tests for saved Gemini assessments in public Demo Mode."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.flavie_snapshot_store import (
    evidence_fingerprint,
    load_snapshot,
    save_snapshot,
    snapshot_path,
)


class FlavieSnapshotTests(unittest.TestCase):

    def setUp(self):
        """Create isolated storage and representative evidence."""
        self.temp = TemporaryDirectory()
        self.snapshot_dir = Path(self.temp.name)

        self.kind = "campaign_investigation"
        self.view_key = "campaign_paid_search"

        self.evidence = [
            {
                "id": "I1",
                "text": (
                    "Paid Search has positive indicative "
                    "contribution across its campaigns."
                ),
            }
        ]

        self.assessment = {
            "summary": (
                "Key finding: Paid Search shows positive "
                "indicative contribution. "
                "Business implication: These are historical "
                "associations with attribution limitations. "
                "Recommended action: Validate campaign performance "
                "before changing investment."
            ),
            "evidence_ids": ["I1"],
        }

    def tearDown(self):
        self.temp.cleanup()

    def save(self):
        return save_snapshot(
            self.kind,
            self.view_key,
            self.evidence,
            self.assessment,
            snapshot_dir=self.snapshot_dir,
        )

    def test_save_and_load_matching_evidence(self):
        path = self.save()

        self.assertTrue(path.is_file())

        loaded = load_snapshot(
            self.kind,
            self.view_key,
            self.evidence,
            snapshot_dir=self.snapshot_dir,
        )

        self.assertEqual(
            loaded["summary"],
            self.assessment["summary"],
        )
        self.assertEqual(loaded["evidence_ids"], ["I1"])

    def test_missing_snapshot_returns_none(self):
        result = load_snapshot(
            self.kind,
            self.view_key,
            self.evidence,
            snapshot_dir=self.snapshot_dir,
        )

        self.assertIsNone(result)

    def test_changed_evidence_invalidates_snapshot(self):
        self.save()

        changed_evidence = [
            {
                "id": "I1",
                "text": "Paid Search contribution has changed.",
            }
        ]

        with self.assertRaisesRegex(
            ValueError, "outdated"
        ):
            load_snapshot(
                self.kind,
                self.view_key,
                changed_evidence,
                snapshot_dir=self.snapshot_dir,
            )

    def test_corrupted_json_is_rejected(self):
        path = snapshot_path(
            self.view_key,
            self.snapshot_dir,
        )

        path.write_text("{invalid json", encoding="utf-8")

        with self.assertRaisesRegex(
            ValueError, "Invalid Flavie snapshot file"
        ):
            load_snapshot(
                self.kind,
                self.view_key,
                self.evidence,
                snapshot_dir=self.snapshot_dir,
            )

    def test_invented_financial_number_is_rejected(self):
        invalid = dict(self.assessment)

        invalid["summary"] = (
            "Key finding: This channel generated €999,999.00 "
            "in contribution. "
            "Business implication: The result appears strong. "
            "Recommended action: Review the performance."
        )

        with self.assertRaises(ValueError):
            save_snapshot(
                self.kind,
                self.view_key,
                self.evidence,
                invalid,
                snapshot_dir=self.snapshot_dir,
            )

    def test_invalid_filename_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError, "Invalid Flavie snapshot key"
        ):
            snapshot_path(
                "../unsafe_path",
                self.snapshot_dir,
            )

    def test_loading_snapshot_never_calls_gemini(self):
        self.save()

        with patch(
            "src.flavie_ai.generate",
            side_effect=AssertionError(
                "Gemini must not run when loading snapshots"
            ),
        ):
            loaded = load_snapshot(
                self.kind,
                self.view_key,
                self.evidence,
                snapshot_dir=self.snapshot_dir,
            )

        self.assertIsNotNone(loaded)


if __name__ == "__main__":
    unittest.main()
