
"""Tests for Flavie's deterministic budget explanations."""

import unittest
from copy import deepcopy

from src.flavie_budget_assessment import build_budget_assessment


def sample_comparison():
    """Small representative fixture using the scenario comparison schema.

    These values are test inputs, not a new model execution.
    """
    return {
        "objective": "contribution",
        "requested_additional_budget_eur": "50000.00",
        "planning_period_days": 30,
        "summary": {
            "recommended": {
                "allocated_additional_budget_eur": "48605.21",
                "unallocated_budget_eur": "1394.79",
                "objective_metric": "40501.60",
                "modeled_extra_purchases": 630.21,
                "modeled_extra_mqls": 117.29,
                "modeled_eventual_crm_won_revenue_eur": "126508.00",
                "channels": {
                    "Paid Search": "23175.62",
                    "Paid Social": "10944.15",
                    "Retail Media": "14485.44",
                },
            },
            "proportional": {
                "objective_metric": "4226.92",
            },
        },
    }


class BudgetAssessmentTests(unittest.TestCase):

    def test_contribution_assessment(self):
        comparison = sample_comparison()
        assessment = build_budget_assessment(comparison)

        self.assertEqual(
            assessment["source"], "deterministic_python"
        )

        self.assertIn(
            "€48,605.21", assessment["key_finding"]
        )
        self.assertIn(
            "€1,394.79", assessment["key_finding"]
        )
        self.assertIn(
            "Paid Search", assessment["key_finding"]
        )

        self.assertIn(
            "€36,274.68",
            assessment["business_implication"],
        )
        self.assertIn(
            "not revenue booked",
            assessment["business_implication"],
        )

    def test_purchases_objective(self):
        comparison = sample_comparison()
        comparison["objective"] = "purchases"

        comparison["summary"]["recommended"][
            "objective_metric"
        ] = 630.21

        comparison["summary"]["proportional"][
            "objective_metric"
        ] = 668.88

        assessment = build_budget_assessment(comparison)

        self.assertIn(
            "modeled ecommerce purchases",
            assessment["key_finding"],
        )
        self.assertIn(
            "38.67 less",
            assessment["business_implication"],
        )

    def test_zero_budget(self):
        comparison = sample_comparison()
        comparison["requested_additional_budget_eur"] = "0.00"

        recommended = comparison["summary"]["recommended"]
        recommended["allocated_additional_budget_eur"] = "0.00"
        recommended["unallocated_budget_eur"] = "0.00"
        recommended["objective_metric"] = "0.00"
        recommended["channels"] = {}

        comparison["summary"]["proportional"][
            "objective_metric"
        ] = "0.00"

        assessment = build_budget_assessment(comparison)

        self.assertIn(
            "No additional channel investment",
            assessment["key_finding"],
        )

    def test_rejects_budget_mismatch(self):
        comparison = sample_comparison()

        comparison["summary"]["recommended"][
            "allocated_additional_budget_eur"
        ] = "49000.00"

        with self.assertRaisesRegex(
            ValueError, "does not reconcile"
        ):
            build_budget_assessment(comparison)

    def test_rejects_unknown_objective(self):
        comparison = sample_comparison()
        comparison["objective"] = "unknown"

        with self.assertRaisesRegex(
            ValueError, "Unsupported budget objective"
        ):
            build_budget_assessment(comparison)


if __name__ == "__main__":
    unittest.main()
