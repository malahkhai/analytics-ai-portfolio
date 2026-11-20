from decimal import Decimal
from google.cloud import bigquery

PROJECT = "signal-investigator-analytics"
DATASET = "marketing_performance_dev"
LOCATION = "US"


def fetch_objective_performance():
    client = bigquery.Client(project=PROJECT)

    query = f"""
        SELECT
            channel,
            objective,
            campaigns,
            marketing_spend_eur,
            ecommerce_revenue_eur,
            crm_won_revenue_eur,
            combined_marketing_associated_revenue_eur,
            indicative_combined_contribution_eur,
            crm_leads,
            mqls,
            sqls,
            closed_won
        FROM `{PROJECT}.{DATASET}.fct_channel_objective_performance`
        ORDER BY channel, objective
    """

    result = client.query(query, location=LOCATION).result()
    return [dict(row.items()) for row in result]



def fetch_campaign_performance():
    """Retrieve validated campaign-level marketing and CRM data."""
    client = bigquery.Client(project=PROJECT)

    query = f"""
        SELECT
            campaign_id,
            campaign_name,
            channel,
            objective,
            market,
            product_category,
            marketing_spend_eur,
            ecommerce_revenue_eur,
            crm_won_revenue_eur,
            combined_marketing_associated_revenue_eur,
            ecommerce_contribution_eur,
            crm_booked_gross_profit_eur,
            indicative_combined_contribution_eur,
            crm_leads,
            mqls,
            sqls,
            opportunities,
            closed_won
        FROM `{PROJECT}.{DATASET}.fct_campaign_performance`
        ORDER BY channel, campaign_id
    """

    result = client.query(query, location=LOCATION).result()
    return [dict(row.items()) for row in result]

if __name__ == "__main__":
    rows = fetch_objective_performance()

    print(f"Channel/objective groups retrieved: {len(rows)}")
    assert len(rows) == 13, "Unexpected reporting row count"

    paid_social = [
        row for row in rows
        if row["channel"] == "Paid Social"
    ]

    assert len(paid_social) == 3, "Expected three Paid Social objectives"

    print("\nPAID SOCIAL — FINANCIAL EVIDENCE")
    print("-" * 60)

    for row in paid_social:
        contribution = Decimal(
            str(row["indicative_combined_contribution_eur"])
        )
        print(
            f"{row['objective']:12} "
            f"Campaigns: {row['campaigns']} "
            f"Contribution: €{contribution:,.2f}"
        )

    total = sum(
        Decimal(str(row["indicative_combined_contribution_eur"]))
        for row in paid_social
    )

    print("-" * 60)
    print(f"Paid Social total contribution: €{total:,.2f}")
