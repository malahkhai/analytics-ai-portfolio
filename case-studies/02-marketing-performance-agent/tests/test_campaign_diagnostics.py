import unittest
from decimal import Decimal

from src.campaign_diagnostics import investigate_campaigns


def campaign(
    campaign_id,
    objective="Sales",
    contribution="50.00",
    channel="Paid Social",
):
    contribution = Decimal(contribution)

    return {
        "campaign_id": campaign_id,
        "campaign_name": f"Test {campaign_id}",
        "channel": channel,
        "objective": objective,
        "market": "FR",
        "marketing_spend_eur": Decimal("100.00"),
        "ecommerce_revenue_eur": Decimal("200.00"),
        "crm_won_revenue_eur": Decimal("50.00"),
        "combined_marketing_associated_revenue_eur": Decimal("250.00"),
        "ecommerce_contribution_eur": contribution - Decimal("20.00"),
        "crm_booked_gross_profit_eur": Decimal("20.00"),
        "indicative_combined_contribution_eur": contribution,
        "crm_leads": 10,
        "mqls": 6,
        "sqls": 3,
        "opportunities": 2,
        "closed_won": 1,
    }


class CampaignDiagnosticsTests(unittest.TestCase):

    def test_contribution_totals(self):
        rows = [
            campaign("C001", "Awareness", "-200.00"),
            campaign("C002", "Leads", "130.00"),
            campaign("C003", "Sales", "20.00"),
        ]

        report = investigate_campaigns(rows)
        financial = report["financial_evidence"]

        self.assertEqual(
            financial["positive_contribution_eur"], "150.00"
        )
        self.assertEqual(
            financial["negative_contribution_eur"], "-200.00"
        )
        self.assertEqual(
            financial["net_indicative_contribution_eur"], "-50.00"
        )

    def test_campaigns_sorted_by_contribution(self):
        rows = [
            campaign("C001", contribution="100"),
            campaign("C002", contribution="-100"),
            campaign("C003", contribution="20"),
        ]

        report = investigate_campaigns(rows)

        self.assertEqual(
            [r["campaign_id"] for r in report["campaign_evidence"]],
            ["C002", "C003", "C001"],
        )

    def test_negative_campaign_identified(self):
        rows = [
            campaign("C001", contribution="-25"),
            campaign("C002", contribution="50"),
        ]

        report = investigate_campaigns(rows)

        self.assertEqual(report["negative_campaign_ids"], ["C001"])

    def test_other_channels_excluded(self):
        rows = [
            campaign("C001", channel="Paid Social"),
            campaign("C002", channel="Paid Search"),
        ]

        report = investigate_campaigns(rows, channel="Paid Social")

        self.assertEqual(report["campaign_count"], 1)

    def test_duplicate_campaigns_rejected(self):
        rows = [campaign("C001"), campaign("C001")]

        with self.assertRaises(ValueError):
            investigate_campaigns(rows)

    def test_negative_spend_rejected(self):
        row = campaign("C001")
        row["marketing_spend_eur"] = Decimal("-10")

        with self.assertRaises(ValueError):
            investigate_campaigns([row])

    def test_revenue_mismatch_rejected(self):
        row = campaign("C001")
        row["combined_marketing_associated_revenue_eur"] = Decimal("999")

        with self.assertRaises(ValueError):
            investigate_campaigns([row])

    def test_contribution_mismatch_rejected(self):
        row = campaign("C001")
        row["indicative_combined_contribution_eur"] = Decimal("999")

        with self.assertRaises(ValueError):
            investigate_campaigns([row])

    def test_unknown_channel_rejected(self):
        with self.assertRaises(ValueError):
            investigate_campaigns(
                [campaign("C001")],
                channel="Unknown",
            )


if __name__ == "__main__":
    unittest.main()
