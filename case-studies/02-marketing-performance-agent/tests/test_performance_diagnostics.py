import unittest
from decimal import Decimal

from src.performance_diagnostics import investigate_channel


def example_row(objective, contribution, ecommerce="100.00", crm="20.00"):
    return {
        "channel": "Paid Social",
        "objective": objective,
        "campaigns": 1,
        "marketing_spend_eur": Decimal("50.00"),
        "ecommerce_revenue_eur": Decimal(ecommerce),
        "crm_won_revenue_eur": Decimal(crm),
        "combined_marketing_associated_revenue_eur":
            Decimal(ecommerce) + Decimal(crm),
        "indicative_combined_contribution_eur": Decimal(contribution),
        "crm_leads": 10,
        "mqls": 6,
        "sqls": 3,
        "closed_won": 1,
    }


class PerformanceDiagnosticsTests(unittest.TestCase):

    def test_paid_social_contribution_reconciles(self):
        rows = [
            example_row("Awareness", "-325746.80"),
            example_row("Leads", "157766.47"),
            example_row("Sales", "56868.09"),
        ]

        report = investigate_channel(rows)

        financial = report["financial_evidence"]

        self.assertEqual(
            Decimal(financial["positive_contribution_eur"]),
            Decimal("214634.56")
        )
        self.assertEqual(
            Decimal(financial["negative_contribution_eur"]),
            Decimal("-325746.80")
        )
        self.assertEqual(
            Decimal(financial["net_contribution_eur"]),
            Decimal("-111112.24")
        )
        self.assertEqual(
            report["negative_objectives"],
            ["Awareness"]
        )

    def test_positive_channel_status(self):
        rows = [example_row("Sales", "100.00")]

        report = investigate_channel(rows)

        self.assertEqual(
            report["status"],
            "non_negative_indicative_contribution"
        )

    def test_duplicate_objectives_rejected(self):
        rows = [
            example_row("Sales", "100"),
            example_row("Sales", "200"),
        ]

        with self.assertRaises(ValueError):
            investigate_channel(rows)

    def test_missing_financial_value_rejected(self):
        row = example_row("Sales", "100")
        row["indicative_combined_contribution_eur"] = None

        with self.assertRaises(ValueError):
            investigate_channel([row])

    def test_revenue_mismatch_rejected(self):
        row = example_row("Sales", "100")
        row["combined_marketing_associated_revenue_eur"] = Decimal("999")

        with self.assertRaises(ValueError):
            investigate_channel([row])

    def test_unknown_channel_rejected(self):
        rows = [example_row("Sales", "100")]

        with self.assertRaises(ValueError):
            investigate_channel(rows, channel="Unknown Channel")


if __name__ == "__main__":
    unittest.main()
