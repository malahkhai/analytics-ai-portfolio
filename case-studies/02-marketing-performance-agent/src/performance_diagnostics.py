import json
from decimal import Decimal
from pathlib import Path


def amount(value):
    if value is None:
        raise ValueError("Missing financial value")
    return Decimal(str(value))


def investigate_channel(rows, channel="Paid Social"):
    selected = [r for r in rows if r["channel"] == channel]

    if not selected:
        raise ValueError(f"No data found for channel: {channel}")

    objectives = [r["objective"] for r in selected]
    if len(objectives) != len(set(objectives)):
        raise ValueError("Duplicate channel/objective groups")

    evidence = []

    for row in selected:
        ecommerce = amount(row["ecommerce_revenue_eur"])
        crm = amount(row["crm_won_revenue_eur"])
        combined = amount(
            row["combined_marketing_associated_revenue_eur"]
        )
        contribution = amount(
            row["indicative_combined_contribution_eur"]
        )

        if abs(combined - (ecommerce + crm)) > Decimal("0.01"):
            raise ValueError(
                f"Revenue reconciliation failed: {row['objective']}"
            )

        evidence.append({
            "objective": row["objective"],
            "campaigns": int(row["campaigns"]),
            "marketing_spend_eur": str(
                amount(row["marketing_spend_eur"])
            ),
            "combined_revenue_eur": str(combined),
            "indicative_contribution_eur": str(contribution),
            "crm_leads": int(row["crm_leads"]),
            "mqls": int(row["mqls"]),
            "sqls": int(row["sqls"]),
            "closed_won": int(row["closed_won"]),
        })

    total = sum(
        (
            amount(r["indicative_contribution_eur"])
            for r in evidence
        ),
        Decimal("0")
    )

    positives = sum(
        (
            amount(r["indicative_contribution_eur"])
            for r in evidence
            if amount(r["indicative_contribution_eur"]) > 0
        ),
        Decimal("0")
    )

    negatives = sum(
        (
            amount(r["indicative_contribution_eur"])
            for r in evidence
            if amount(r["indicative_contribution_eur"]) < 0
        ),
        Decimal("0")
    )

    negative_objectives = [
        r["objective"]
        for r in evidence
        if amount(r["indicative_contribution_eur"]) < 0
    ]

    return {
        "agent": "Marketing Performance Agent",
        "investigation_type": "channel_objective_performance",
        "channel": channel,
        "source": "BigQuery fct_channel_objective_performance",
        "financial_evidence": {
            "positive_contribution_eur": str(positives),
            "negative_contribution_eur": str(negatives),
            "net_contribution_eur": str(total),
        },
        "status": (
            "negative_indicative_contribution"
            if total < 0
            else "non_negative_indicative_contribution"
        ),
        "negative_objectives": negative_objectives,
        "objective_evidence": evidence,
        "recommended_checks": [
            "Compare performance against each campaign objective",
            "Review campaign-level spend and acquisition efficiency",
            "Investigate CRM lead quality and closed-won outcomes",
            "Assess awareness measurement and longer-term effects",
        ],
        "limitations": [
            "Synthetic marketing and CRM data",
            "Indicative contribution excludes unmodeled selling costs",
            "Attributed revenue does not establish causal ROI",
            "No incremental budget forecast has been calculated",
        ],
    }


def main():
    from src.bigquery_reader import fetch_objective_performance

    rows = fetch_objective_performance()
    investigation = investigate_channel(rows)

    output = Path("outputs/marketing_diagnostics.json")
    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(investigation, indent=2),
        encoding="utf-8",
    )

    print("INVESTIGATION:", investigation["channel"])
    print("STATUS:", investigation["status"])

    financial = investigation["financial_evidence"]

    print(
        "Positive contribution: €",
        financial["positive_contribution_eur"],
    )
    print(
        "Negative contribution: €",
        financial["negative_contribution_eur"],
    )
    print(
        "Net contribution: €",
        financial["net_contribution_eur"],
    )

    print("Evidence saved:", output)


if __name__ == "__main__":
    main()
