"""Synthetic CRM-captured B2B inquiries and opportunities linked to campaign data.

This is NOT Salesforce data. CRM records model an explicitly sampled subset of
existing marketing lead events; the rest remain aggregate campaign-day leads.
No real people, contacts, email addresses, organizations, or credentials.
"""
from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, timedelta

CRM_SEED = 20261111  # Separate RNG so existing ecommerce outcomes remain unchanged.
CRM_AS_OF_DATE = date(2026, 9, 30)

CRM_LEAD_COLUMNS = [
    "lead_id", "acquired_date", "campaign_id", "channel", "objective", "market",
    "product_category", "lead_type", "capture_basis", "qualification_score",
    "lifecycle_stage", "mql_date", "sql_date", "opportunity_id",
]
CRM_OPPORTUNITY_COLUMNS = [
    "opportunity_id", "lead_id", "campaign_id", "channel", "objective", "market",
    "product_category", "created_date", "stage", "stage_probability",
    "opportunity_amount_eur", "expected_close_date", "actual_close_date",
    "closed_won_revenue_eur", "booked_gross_profit_eur",
    "weighted_open_pipeline_eur", "lost_reason", "snapshot_as_of_date",
]

# Of ALL simulated marketing lead events, only some are captured as B2B CRM
# inquiries. This rate varies by campaign objective. CRM is NOT a census of leads.
CRM_CAPTURE_RATE = {"Sales": 0.045, "Leads": 0.18, "Awareness": 0.024}
CHANNEL_SCORE = {
    "Paid Search": 61, "Paid Social": 48, "Programmatic Display": 43,
    "Online Video": 41, "Retail Media": 64, "Affiliate": 56,
}
OPEN_STAGE_PROBABILITY = {"Discovery": 0.20, "Proposal": 0.50, "Negotiation": 0.75}
LOST_REASONS = ("Budget", "Timing", "Competitor", "Not a fit")


def euros(value: float) -> str:
    return f"{value:.2f}"


def money_rounded(value: Decimal) -> Decimal:
    """Financial amounts use decimal half-up rounding to cents."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def bounded(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def generate_crm_records(
    campaign_rows: list[dict], daily_rows: list[dict], rng: random.Random
) -> tuple[list[dict], list[dict]]:
    """Enrich daily rows in-place with CRM counts, generate linked CRM snapshots.

    This function does not alter existing aggregate lead, purchase, spend or
    revenue fields. Individual IDs and amounts are synthetic, not person data.
    """
    campaign_by_id = {row["campaign_id"]: row for row in campaign_rows}
    leads: list[dict] = []
    opportunities: list[dict] = []

    for day_row in daily_rows:
        campaign_id = day_row["campaign_id"]
        campaign = campaign_by_id[campaign_id]
        acquired = date.fromisoformat(day_row["date"])
        capture_rate = CRM_CAPTURE_RATE[day_row["objective"]]
        captured = 0

        for _ in range(int(day_row["leads"])):
            if rng.random() >= capture_rate:
                continue
            captured += 1
            lead_id = f"L{len(leads) + 1:06d}"
            score = round(bounded(
                rng.gauss(CHANNEL_SCORE[day_row["channel"]], 17)
                + (7 if day_row["objective"] == "Leads" else -5 if day_row["objective"] == "Awareness" else 0),
                1, 99,
            ))
            mql_date = ""
            sql_date = ""
            opportunity_id = ""
            lifecycle = "Nurture"

            mql_rate = bounded(0.16 + score / 130, 0.12, 0.88)
            if rng.random() < mql_rate:
                mql = acquired + timedelta(days=rng.randint(0, 7))
                mql_date = mql.isoformat()
                lifecycle = "MQL"
                sql_rate = bounded(0.13 + score / 200, 0.13, 0.67)
                if rng.random() < sql_rate:
                    sql = mql + timedelta(days=rng.randint(1, 12))
                    sql_date = sql.isoformat()
                    lifecycle = "SQL"
                    if rng.random() < bounded(0.49 + score / 460, 0.49, 0.72):
                        lifecycle = "Opportunity"
                        opportunity_id = f"O{len(opportunities) + 1:06d}"
                        created = sql + timedelta(days=rng.randint(1, 8))
                        due = created + timedelta(days=rng.randint(25, 88))
                        amount = round(float(campaign["avg_order_value_eur"]) * rng.randint(18, 96)
                                       * rng.uniform(0.87, 1.13), 2)

                        # Snapshot taken after the six-month campaign activity.
                        # Some opportunities remain open as of this explicit date.
                        eligible_to_close = due <= CRM_AS_OF_DATE
                        is_closed = eligible_to_close and rng.random() < 0.88
                        stage = ""
                        closed_on = ""
                        closed_won_revenue = 0.0
                        booked_profit = 0.0
                        weighted_pipeline = 0.0
                        lost_reason = ""
                        if is_closed:
                            closed_on = due.isoformat()
                            # Channel quality affects win likelihood; this is
                            # simulated, not an observed conversion lift.
                            win_rate = bounded(0.19 + score / 205, 0.19, 0.72)
                            if rng.random() < win_rate:
                                stage = "Closed Won"
                                closed_won_revenue = amount
                                booked_profit = money_rounded(Decimal(str(amount)) * Decimal(campaign["gross_margin_rate"]))
                            else:
                                stage = "Closed Lost"
                                lost_reason = rng.choice(LOST_REASONS)
                        else:
                            stage = rng.choices(
                                list(OPEN_STAGE_PROBABILITY), weights=(0.2, 0.45, 0.35), k=1
                            )[0]
                            # Reforecast stalled opportunities after snapshot.
                            if due <= CRM_AS_OF_DATE:
                                due = CRM_AS_OF_DATE + timedelta(days=rng.randint(7, 50))
                            weighted_pipeline = money_rounded(
                                Decimal(str(amount)) * Decimal(str(OPEN_STAGE_PROBABILITY[stage]))
                            )

                        probability = (1.0 if stage == "Closed Won" else 0.0 if stage == "Closed Lost"
                                       else OPEN_STAGE_PROBABILITY[stage])
                        opportunities.append({
                            "opportunity_id": opportunity_id, "lead_id": lead_id,
                            "campaign_id": campaign_id, "channel": day_row["channel"],
                            "objective": day_row["objective"], "market": day_row["market"],
                            "product_category": day_row["product_category"],
                            "created_date": created.isoformat(), "stage": stage,
                            "stage_probability": f"{probability:.2f}",
                            "opportunity_amount_eur": euros(amount),
                            "expected_close_date": due.isoformat(),
                            "actual_close_date": closed_on,
                            "closed_won_revenue_eur": euros(closed_won_revenue),
                            "booked_gross_profit_eur": euros(booked_profit),
                            "weighted_open_pipeline_eur": euros(weighted_pipeline),
                            "lost_reason": lost_reason,
                            "snapshot_as_of_date": CRM_AS_OF_DATE.isoformat(),
                        })
            else:
                if rng.random() < 0.20:
                    lifecycle = "Disqualified"

            leads.append({
                "lead_id": lead_id, "acquired_date": acquired.isoformat(),
                "campaign_id": campaign_id, "channel": day_row["channel"],
                "objective": day_row["objective"], "market": day_row["market"],
                "product_category": day_row["product_category"],
                "lead_type": "Synthetic B2B bulk-order inquiry",
                "capture_basis": "Modeled CRM-captured subset of marketing leads",
                "qualification_score": score, "lifecycle_stage": lifecycle,
                "mql_date": mql_date, "sql_date": sql_date,
                "opportunity_id": opportunity_id,
            })

        day_row["crm_captured_leads"] = captured

    return leads, opportunities
