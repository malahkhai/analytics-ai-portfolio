import unittest

from src.flavie_storytelling import split_flavie_story


class ExecutiveStorytellingTests(unittest.TestCase):
    def test_three_explicit_sections(self):
        summary = (
            "Key finding: Spend was €3,108,776.31.\n\n"
            "Business implication: Contribution was €599,178.13.\n\n"
            "Recommended action: Check the historical CRM cohort assumptions."
        )
        self.assertEqual(split_flavie_story(summary), [
            ("Key finding", "Spend was €3,108,776.31."),
            ("Business implication", "Contribution was €599,178.13."),
            ("Recommended action", "Check the historical CRM cohort assumptions."),
        ])

    def test_inline_legacy_labels_from_real_gemini_output(self):
        summary = (
            "Executive Assessment: Paid Social generated €-111,112.24. "
            "Why it matters: The campaign mix suggests different outcomes. "
            "Next validation check: Review attribution before reallocating."
        )
        self.assertEqual(split_flavie_story(summary), [
            ("Key finding", "Paid Social generated €-111,112.24."),
            ("Business implication", "The campaign mix suggests different outcomes."),
            ("Recommended action", "Review attribution before reallocating."),
        ])

    def test_markdown_bold_labels(self):
        summary = "**Key finding:** C005 €273,315.14. **Recommended action:** Investigate C010."
        self.assertEqual(split_flavie_story(summary), [
            ("Key finding", "C005 €273,315.14."),
            ("Recommended action", "Investigate C010."),
        ])

    def test_nolabel_preserves_entire_existing_text(self):
        summary = "Paid Search was strongest at €788,539.14. Marketing attribution is not causal."
        self.assertEqual(split_flavie_story(summary), [("Assessment", summary)])

    def test_missing_sections_are_not_invented(self):
        self.assertEqual(
            split_flavie_story("Key finding: €50,000 planned, with €1,394.79 unspent."),
            [("Key finding", "€50,000 planned, with €1,394.79 unspent.")],
        )

    def test_narrative_prefix_is_preserved(self):
        summary = "Paid Search led contribution. Why it matters: Results differ. Next step: Validate assisted sales."
        self.assertEqual(split_flavie_story(summary), [
            ("Key finding", "Paid Search led contribution."),
            ("Business implication", "Results differ."),
            ("Recommended action", "Validate assisted sales."),
        ])

    def test_blank_and_invalid_inputs(self):
        self.assertEqual(split_flavie_story("  "), [])
        with self.assertRaises(TypeError):
            split_flavie_story(None)

    def test_exact_numerical_strings_preserved(self):
        original = "Key finding: €48,605.21 allocated and €1,394.79 unallocated."
        output = " ".join(s for _, s in split_flavie_story(original))
        self.assertIn("€48,605.21", output)
        self.assertIn("€1,394.79", output)
        self.assertNotIn("€50,000", output)


if __name__ == '__main__':
    unittest.main()
