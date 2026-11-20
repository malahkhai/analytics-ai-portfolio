import json
from decimal import Decimal
from pathlib import Path

from src.bigquery_reader import fetch_campaign_performance
from src.performance_diagnostics import amount


CENT = Decimal("0.01")


def euros(value):
    return str(value.quantize(CENT))


def investigate_campaigns(rows, channel="Paid Social"):
    selected = [row for row in rows if row["channel"] == channel]

    if not selected:
        raise ValueError(f"No campaigns found for {channel}")

    ids = [row["campaign_id"] for row in selected]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate campaign IDs")

    evidence = []

    for row in selected:
        spend = amount(row["marketing_spend_eur"])
        ecommerce = amount(row["ecommerce_revenue_eur"])
        crm = amount(row["crm_won_revenue_eur"])
        combined = amount(
            row["combined_marketing_associated_revenue_eur"]
        )
        ecom_contribution = amount(
            row["ecommerce_contribution_eur"]
        )
        crm_profit = amount(
            row["crm_booked_gross_profit_eur"]
        )
        contribution = amount(
            row["indicative_combined_contribution_eur"]
        )

        if spend < 0:
            raise ValueError("Negative marketing spend")

        if abs(combined - ecommerce - crm) > CENT:
            raise ValueError(
                f"Revenue mismatch: {row['campaign_id']}"
            )

        if abs(
            contribution - ecom_contribution - crm_profit
        ) > CENT:
            raise ValueError(
                f"Contribution mismatch: {row['campaign_id']}"
            )

        evidence.append({
            "campaign_id": row["campaign_id"],
            "campaign_name": row["campaign_name"],
            "objective": row["objective"],
            "market": row["market"],
            "marketing_spend_eur": euros(spend),
            "ecommerce_revenue_eur": euros(ecommerce),
            "crm_won_revenue_eur": euros(crm),
            "combined_revenue_eur": euros(combined),
            "indicative_contribution_eur": euros(contribution),
            "crm_leads": int(row["crm_leads"]),
            "mqls": int(row["mqls"]),
            "sqls": int(row["sqls"]),
            "opportunities": int(row["opportunities"]),
            "closed_won": int(row["closed_won"]),
        })

    evidence.sort(
        key=lambda r: (
            Decimal(r["indicative_contribution_eur"]),
            r["campaign_id"],
        )
    )

    positive = sum(
        (
            Decimal(r["indicative_contribution_eur"])
            for r in evidence
            if Decimal(r["indicative_contribution_eur"]) > 0
        ),
        Decimal("0"),
    )

    negative = sum(
        (
            Decimal(r["indicative_contribution_eur"])
            for r in evidence
            if Decimal(r["indicative_contribution_eur"]) < 0
        ),
        Decimal("0"),
    )

    return {
        "agent": "Marketing Performance Agent",
        "investigation_type": "campaign_performance",
        "channel": channel,
        "source": "BigQuery fct_campaign_performance",
        "campaign_count": len(evidence),
        "financial_evidence": {
            "positive_contribution_eur": euros(positive),
            "negative_contribution_eur": euros(negative),
            "net_indicative_contribution_eur":
                euros(positive + negative),
        },
        "status": (
            "negative_indicative_contribution"
            if positive + negative < 0
            else "non_negative_indicative_contribution"
        ),
        "negative_campaign_ids": [
            r["campaign_id"]
            for r in evidence
            if Decimal(r["indicative_contribution_eur"]) < 0
        ],
        "campaign_evidence": evidence,
        "recommended_checks": [
            "Review performance against campaign objectives",
            "Investigate campaigns with negative contribution",
            "Compare CRM qualification and sales outcomes",
            "Assess unmeasured awareness and brand effects",
        ],
        "limitations": [
            "All marketing and CRM records are synthetic",
            "Revenue is marketing-associated, not causal lift",
            "Indicative contribution excludes unmodeled costs",
            "Awareness effects are not fully valued",
            "No incremental budget simulation is included",
        ],
    }


def main():
    rows = fetch_campaign_performance()
    report = investigate_campaigns(rows, "Paid Social")

    output = Path("outputs/campaign_diagnostics.json")
    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("CAMPAIGN INVESTIGATION:", report["channel"])
    print("Campaigns:", report["campaign_count"])
    print("Status:", report["status"])

    for row in report["campaign_evidence"]:
        print(
            row["campaign_id"],
            row["objective"],
            "€" + row["indicative_contribution_eur"],
        )

    print(
        "NET CONTRIBUTION: €" +
        report["financial_evidence"][
            "net_indicative_contribution_eur"
        ]
    )
    print("Evidence saved:", output)


if __name__ == "__main__":
    main()
