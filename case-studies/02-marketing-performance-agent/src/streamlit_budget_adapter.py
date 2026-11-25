"""Read versioned synthetic case-study inputs and serve the existing scenario engine.

No Streamlit dependency in this module: numerical decisions stay in tested Python.
"""
from __future__ import annotations

import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from src.budget_comparison import (
    compare_allocations,
    channel_safe_capacities,
)
from src.budget_response_model import read_rows

ROOT = Path(__file__).resolve().parents[1]
CHANNELS = (
    "Affiliate", "Online Video", "Paid Search", "Paid Social",
    "Programmatic Display", "Retail Media",
)
OBJECTIVE_LABELS = {
    "Maximize indicative contribution": "contribution",
    "Maximize modeled revenue": "revenue",
    "Maximize ecommerce purchases": "purchases",
    "Maximize qualified leads (MQLs)": "qualified_leads",
}


def load_inputs(root: Path = ROOT) -> dict:
    """Return local reproducible data; deployed UI need not hold cloud keys."""
    data = root / "data"
    # Preferred: versioned model artifact packaged with the application
    artifact_path = root / "artifacts" / "response_calibration.json"

    # Fallback: locally generated development output
    development_path = root / "outputs" / "response_calibration.json"

    calibration_path = (
        artifact_path if artifact_path.is_file() else development_path
    )

    if not calibration_path.is_file():
        raise FileNotFoundError(
            "Calibration model missing from artifacts/ and outputs/. "
            "Run: python -m src.budget_response_model"
        )
    return {
        "campaigns": read_rows(data / "campaigns.csv"),
        "daily": read_rows(data / "campaign_daily.csv"),
        "crm_leads": read_rows(data / "crm_leads.csv"),
        "crm_opportunities": read_rows(data / "crm_opportunities.csv"),
        "calibration": json.loads(calibration_path.read_text(encoding="utf-8")),
    }


def compare(data: dict, budget_eur: int, allowed: list[str], manual: dict,
            objective: str, *, historical_mix: bool = False) -> dict:
    """Do not recalculate forecasts here: delegate to validated simulator."""
    if not allowed:
        raise ValueError("Select at least one eligible marketing channel")
    if objective not in OBJECTIVE_LABELS.values():
        raise ValueError("Unsupported objective")
    return compare_allocations(
        data["campaigns"], data["daily"], data["crm_leads"],
        data["crm_opportunities"], data["calibration"],
        extra_budget_eur=f"{budget_eur:.2f}",
        manual_channels=manual,
        eligible_channels=allowed,
        objective=objective,
        historical_mix=historical_mix,
    )

def channel_capacities(
    data: dict,
    allowed: list[str],
) -> dict[str, Decimal]:
    """Expose model-supported channel capacities to Streamlit.

    Uses the exact campaign headroom calculations enforced
    by the comparison engine. No hardcoded channel limits.
    """
    if not allowed:
        raise ValueError(
            "Select at least one eligible marketing channel"
        )

    return channel_safe_capacities(
        data["campaigns"],
        data["daily"],
        data["crm_leads"],
        data["crm_opportunities"],
        data["calibration"],
        allowed,
    )

def channel_history(data: dict) -> list[dict]:
    """Aggregate historical synthetic cohort values, without mixing pipeline with booked sales."""
    totals = defaultdict(lambda: {
        "spend": Decimal(0), "ecom_revenue": Decimal(0),
        "ecom_contribution": Decimal(0), "crm_won_revenue": Decimal(0),
        "crm_booked_gp": Decimal(0), "leads": 0, "purchases": 0,
        "crm_leads": 0, "opportunities": 0,
    })
    for row in data["daily"]:
        r = totals[row["channel"]]
        for key, field in (
            ("spend", "actual_spend_eur"),
            ("ecom_revenue", "attributed_revenue_eur"),
            ("ecom_contribution", "contribution_after_media_eur"),
        ):
            r[key] += Decimal(row[field])
        r["leads"] += int(row["leads"])
        r["purchases"] += int(row["purchases"])
    for row in data["crm_leads"]:
        totals[row["channel"]]["crm_leads"] += 1
    for row in data["crm_opportunities"]:
        r = totals[row["channel"]]
        r["opportunities"] += 1
        r["crm_won_revenue"] += Decimal(row["closed_won_revenue_eur"])
        r["crm_booked_gp"] += Decimal(row["booked_gross_profit_eur"])
    result = []
    for channel in CHANNELS:
        r = totals[channel]
        result.append({
            "Channel": channel,
            "Spend (€)": float(r["spend"]),
            "Ecommerce revenue (€)": float(r["ecom_revenue"]),
            "CRM won revenue (€)": float(r["crm_won_revenue"]),
            "Associated revenue (€)": float(r["ecom_revenue"] + r["crm_won_revenue"]),
            "Indicative contribution (€)": float(r["ecom_contribution"] + r["crm_booked_gp"]),
            "Ecommerce ROAS": round(float(r["ecom_revenue"] / r["spend"]), 2) if r["spend"] else None,
            "Purchases": r["purchases"],
            "Marketing leads": r["leads"],
            "CRM-captured leads": r["crm_leads"],
            "Opportunities": r["opportunities"],
        })
    return result



def campaign_history(data: dict, channel: str) -> list[dict]:
    """Historical synthetic campaign rows, aggregated separately to avoid fan-out.

    The source contains campaign spend and ecommerce outcomes, plus independent
    B2B opportunity revenue; association is not causal attribution.
    """
    if channel not in CHANNELS:
        raise ValueError(f"Unknown channel: {channel}")
    campaigns = {c["campaign_id"]: c for c in data["campaigns"] if c["channel"] == channel}
    totals = {cid: {
        "spend": Decimal("0"), "ecom": Decimal("0"),
        "ecom_contribution": Decimal("0"), "crm": Decimal("0"),
        "crm_gp": Decimal("0"), "leads": 0, "purchases": 0,
        "crm_leads": 0, "mqls": 0, "sqls": 0, "opps": 0, "won": 0,
    } for cid in campaigns}
    for row in data["daily"]:
        cid = row["campaign_id"]
        if cid not in totals:
            continue
        t = totals[cid]
        t["spend"] += Decimal(row["actual_spend_eur"])
        t["ecom"] += Decimal(row["attributed_revenue_eur"])
        t["ecom_contribution"] += Decimal(row["contribution_after_media_eur"])
        t["leads"] += int(row["leads"])
        t["purchases"] += int(row["purchases"])
    for row in data["crm_leads"]:
        cid = row["campaign_id"]
        if cid not in totals:
            continue
        t = totals[cid]
        t["crm_leads"] += 1
        t["mqls"] += bool(row["mql_date"])
        t["sqls"] += bool(row["sql_date"])
    for row in data["crm_opportunities"]:
        cid = row["campaign_id"]
        if cid not in totals:
            continue
        t = totals[cid]
        t["crm"] += Decimal(row["closed_won_revenue_eur"])
        t["crm_gp"] += Decimal(row["booked_gross_profit_eur"])
        t["opps"] += 1
        t["won"] += row["stage"] == "Closed Won"
    result = []
    for cid, c in campaigns.items():
        t = totals[cid]
        result.append({
            "Campaign": cid, "Campaign name": c["campaign_name"],
            "Channel": channel, "Objective": c["objective"], "Market": c["market"],
            "Spend (€)": float(t["spend"]), "Ecommerce revenue (€)": float(t["ecom"]),
            "CRM won revenue (€)": float(t["crm"]),
            "Associated revenue (€)": float(t["ecom"] + t["crm"]),
            "Indicative contribution (€)": float(t["ecom_contribution"] + t["crm_gp"]),
            "Purchases": t["purchases"], "Marketing leads": t["leads"],
            "CRM leads": t["crm_leads"], "MQLs": t["mqls"],
            "SQLs": t["sqls"], "Opportunities": t["opps"], "Won deals": t["won"],
        })
    result.sort(key=lambda row: (row["Indicative contribution (€)"], row["Campaign"]))
    return result
