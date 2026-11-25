"""Evidence and scenario orchestration for Flavie's Streamlit interface.

Numerical predictions always come from the existing validated budget engine.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from src.budget_scenarios import _money
from src.streamlit_budget_adapter import CHANNELS, compare


def _eur(value: Any) -> str:
    return f"€{Decimal(str(value)):,.2f}"


def allocation_status(allocations, budget, capacities):
    """Apply the editor’s limits using the same decimal input conversion as the model."""
    amounts = {channel: _money(amount) for channel, amount in allocations.items()}
    remaining = _money(budget) - sum(amounts.values(), Decimal("0"))
    excess = {
        channel: amount - capacities[channel]
        for channel, amount in amounts.items()
        if amount > capacities[channel]
    }
    return remaining, excess


def validate_manual_scenarios(budget: int, eligible: list[str], scenarios: list[dict]) -> None:
    if not (1 <= len(scenarios) <= 3):
        raise ValueError("Save between one and three manual scenarios")
    if not eligible or len(set(eligible)) != len(eligible) or not set(eligible).issubset(CHANNELS):
        raise ValueError("Choose distinct eligible channels from the six paid channels")
    names = set()
    slots = set()
    for index, scenario in enumerate(scenarios, start=1):
        slot = scenario.get("slot", index)
        if type(slot) is not int or not 1 <= slot <= 3 or slot in slots:
            raise ValueError("Scenario slots must be distinct integers from 1 to 3")
        slots.add(slot)
        name = str(scenario.get("name", "")).strip()
        if not (1 <= len(name) <= 60) or name.lower() in names:
            raise ValueError("Scenario names must be nonempty and unique (up to 60 characters)")
        names.add(name.lower())
        alloc = scenario.get("allocations", {})
        if not isinstance(alloc, dict) or not alloc or not set(alloc).issubset(eligible):
            raise ValueError(f"{name}: allocations must use selected channels only")
        total = Decimal("0")
        for ch, value in alloc.items():
            n = Decimal(str(value))
            if n < 0 or n != n.quantize(Decimal("0.01")):
                raise ValueError(f"{name}: allocations must be nonnegative EUR cents")
            total += n
        if not (Decimal("0") < total <= Decimal(str(budget))):
            raise ValueError(f"{name}: allocate some funds without exceeding the shared budget")


def scenario_bundle(data: dict, budget: int, eligible: list[str], objective: str,
                    manual_scenarios: list[dict]) -> dict:
    """Compute 1-3 manual plans plus one shared recommendation and historical-spend benchmark."""
    validate_manual_scenarios(budget, eligible, manual_scenarios)
    shared = None
    manual = []
    for index, scenario in enumerate(manual_scenarios, start=1):
        report = compare(data, budget, eligible, scenario["allocations"], objective, historical_mix=True)
        if shared is None:
            shared = {"recommended": report["summary"]["recommended"],
                      "current_mix": report["summary"]["current_mix"]}
        manual.append({"slot": scenario.get("slot", index), "name": scenario["name"],
                       "allocations": scenario["allocations"],
                       "results": report["summary"]["manual"]})
    return {
        "agent": "Marketing Performance Agent",
        "analyst": "Flavie",
        "planning_period_days": 30,
        "requested_additional_budget_eur": f"{Decimal(str(budget)):.2f}",
        "eligible_channels": list(eligible),
        "objective": objective,
        "manual_scenarios": manual,
        "recommended": shared["recommended"],
        "current_mix": shared["current_mix"],
        "limitations": [
            "The current mix uses full historical spend shares of eligible channels. Any allocation blocked by capacity remains unallocated.",
            "All values derive from synthetic, associational spend-response models; not causal lift.",
            "CRM closed-won revenue is an eventual acquisition-cohort projection, not a 30-day booking.",
            "No valid forecast for 2-8 months is available from this 30-day scenario engine.",
            "Recommendation is a constrained heuristic, not a globally proven optimum.",
            "Indicative contribution excludes some operating and awareness costs and benefits.",
            "Scenario comparison does not provide statistical uncertainty intervals.",
        ],
    }


def scenario_plans(bundle: dict) -> list[tuple[str, str, dict]]:
    """Keep result identity independent of editable scenario names."""
    entries = [
        ("recommended", "Flavie model recommendation", bundle["recommended"]),
        ("current_mix", "Continue the current mix", bundle["current_mix"]),
    ]
    entries.extend(
        (f"manual_{scenario.get('slot', index)}", scenario["name"], scenario["results"])
        for index, scenario in enumerate(bundle["manual_scenarios"], start=1)
    )
    return entries


def scenario_rows(bundle: dict) -> list[dict]:
    baseline = Decimal(bundle["current_mix"]["modeled_incremental_indicative_contribution_eur"])
    rows = []
    for plan_id, name, r in scenario_plans(bundle):
        rows.append({
            "Scenario": name,
            "Plan": "Stakeholder scenario" if plan_id.startswith("manual_") else "Benchmark" if plan_id == "current_mix" else "Recommendation",
            "Allocated (€)": float(r["allocated_additional_budget_eur"]),
            "Unallocated (€)": float(r["unallocated_budget_eur"]),
            "Projected purchases": float(r["modeled_extra_purchases"]),
            "Projected MQLs": float(r["modeled_extra_mqls"]),
            "Ecommerce revenue (€)": float(r["modeled_extra_ecommerce_revenue_eur"]),
            "Eventual CRM won revenue (€)": float(r["modeled_eventual_crm_won_revenue_eur"]),
            "Indicative contribution (€)": float(r["modeled_incremental_indicative_contribution_eur"]),
            "Versus current mix (€)": float(Decimal(r["modeled_incremental_indicative_contribution_eur"]) - baseline),
        })
    return rows


def scenario_channel_rows(bundle: dict, plan_id: str) -> list[dict]:
    plans = scenario_plans(bundle)
    report = next((result for key, _, result in plans if key == plan_id), None)
    if report is None:
        # Existing callers can still pass the public name for an unambiguous plan.
        matches = [result for _, name, result in plans if name == plan_id]
        if len(matches) != 1:
            raise ValueError("Unknown or ambiguous scenario")
        report = matches[0]
    items = []
    for channel in bundle["eligible_channels"]:
        result = report["channel_results"][channel]
        items.append({
            "Channel": channel,
            "Additional budget (€)": float(result["additional_budget_eur"]),
            "Projected purchases": float(result["modeled_extra_purchases"]),
            "Projected marketing leads": float(result["modeled_extra_marketing_leads"]),
            "Ecommerce revenue (€)": float(result["modeled_extra_ecommerce_revenue_eur"]),
            "Eventual CRM revenue (€)": float(result["modeled_eventual_crm_won_revenue_eur"]),
            "Indicative contribution (€)": float(result["modeled_incremental_indicative_contribution_eur"]),
        })
    return items


def recommendation_evidence(bundle: dict) -> list[dict]:
    """Verified facts printed verbatim beside any Gemini narrative."""
    r = bundle["recommended"]
    p = bundle["current_mix"]
    obj = bundle["objective"]
    metric = {"contribution": "indicative contribution (EUR)",
              "revenue": "modeled associated revenue (EUR)",
              "purchases": "modeled purchases",
              "qualified_leads": "modeled CRM MQLs"}[obj]
    evidence = [
        {"id": "R1", "text": (
            f"For the selected objective ({metric}), the heuristic scored "
            f"{float(r['objective_metric']):.2f} versus {float(p['objective_metric']):.2f} for the historical current-mix benchmark."
        )},
        {"id": "R2", "text": (
            f"Recommended spend {_eur(r['allocated_additional_budget_eur'])} of "
            f"{_eur(bundle['requested_additional_budget_eur'])}; "
            f"unallocated {_eur(r['unallocated_budget_eur'])}."
        )},
        {"id": "R3", "text": (
            f"Modeled contribution: recommended {_eur(r['modeled_incremental_indicative_contribution_eur'])} "
            f"versus the current mix {_eur(p['modeled_incremental_indicative_contribution_eur'])}."
        )},
    ]
    for channel, entry in sorted(r["channel_results"].items()):
        spend = Decimal(str(entry["additional_budget_eur"]))
        if spend <= 0:
            continue
        evidence.append({
            "id": f"C{len(evidence)}",
            "text": (
                f"{channel}: allocate {_eur(spend)}, with modeled indicative contribution "
                f"{_eur(entry['modeled_incremental_indicative_contribution_eur'])}, "
                f"modeled purchases {float(entry['modeled_extra_purchases']):.2f}, and eventual "
                f"CRM won revenue {_eur(entry['modeled_eventual_crm_won_revenue_eur'])}."
            ),
        })
    funded = sorted((c for c in r.get("campaign_results", [])
                     if Decimal(str(c["additional_budget_eur"])) > 0),
                    key=lambda c: (-Decimal(str(c["additional_budget_eur"])), c["campaign_id"]))
    for campaign in funded[:3]:
        evidence.append({
            "id": f"P{len(evidence)}",
            "text": (
                f"Campaign {campaign['campaign_id']} ({campaign['channel']}, objective "
                f"{campaign['objective']}) receives {_eur(campaign['additional_budget_eur'])}; "
                f"modeled contribution {_eur(campaign['modeled_incremental_indicative_contribution_eur'])}, "
                f"modeled MQLs {float(campaign['modeled_extra_mqls']):.2f}, and "
                f"modeled purchases {float(campaign['modeled_extra_purchases']):.2f}."
            ),
        })
    for index, plan in enumerate(bundle["manual_scenarios"], start=1):
        slot = plan.get("slot", index)
        result = plan["results"]
        evidence.append({
            "id": f"M{slot}",
            "text": (
                f"Stakeholder scenario {slot} allocates {_eur(result['allocated_additional_budget_eur'])}, "
                f"leaves {_eur(result['unallocated_budget_eur'])} unallocated, and models indicative "
                f"contribution of {_eur(result['modeled_incremental_indicative_contribution_eur'])}."
            ),
        })
    return evidence


def overview_evidence(history: list[dict]) -> list[dict]:
    metric = lambda key: sum(row[key] for row in history)
    winner = max(history, key=lambda row: row["Indicative contribution (€)"])
    loser = min(history, key=lambda row: row["Indicative contribution (€)"])
    return [
        {"id": "O1", "text": f"Synthetic paid media spend: {_eur(metric('Spend (€)'))}."},
        {"id": "O2", "text": f"Ecommerce attributed revenue: {_eur(metric('Ecommerce revenue (€)'))}."},
        {"id": "O3", "text": f"Separate CRM closed-won revenue: {_eur(metric('CRM won revenue (€)'))}."},
        {"id": "O4", "text": f"Indicative combined contribution: {_eur(metric('Indicative contribution (€)'))}."},
        {"id": "O5", "text": f"Top channel by indicative contribution: {winner['Channel']} ({_eur(winner['Indicative contribution (€)'])})."},
        {"id": "O6", "text": f"Lowest channel by indicative contribution: {loser['Channel']} ({_eur(loser['Indicative contribution (€)'])})."},
        {"id": "O7", "text": "Combined marketing-associated revenue from distinct synthetic ecommerce and historical CRM streams: " + _eur(sum(row["Associated revenue (€)"] for row in history)) + "."},
    ]


def campaign_evidence(rows: list[dict], channel: str) -> list[dict]:
    total = sum(Decimal(str(r["Indicative contribution (€)"])) for r in rows)
    negatives = [r for r in rows if r["Indicative contribution (€)"] < 0]
    worst = min(rows, key=lambda r: r["Indicative contribution (€)"])
    best = max(rows, key=lambda r: r["Indicative contribution (€)"])
    return [
        {"id": "I1", "text": f"{channel} contains {len(rows)} synthetic campaigns; indicative contribution {_eur(total)}."},
        {"id": "I2", "text": f"{len(negatives)} of {len(rows)} campaigns have negative indicative contribution."},
        {"id": "I3", "text": f"Lowest contributor is {worst['Campaign']} ({worst['Objective']}) at {_eur(worst['Indicative contribution (€)'])}."},
        {"id": "I4", "text": f"Highest contributor is {best['Campaign']} ({best['Objective']}) at {_eur(best['Indicative contribution (€)'])}."},
        {"id": "I5", "text": f"Leading campaign {best['Campaign']} ({best['Objective']}): indicative contribution {_eur(best['Indicative contribution (€)'])}; spend {_eur(best['Spend (€)'])}; associated revenue {_eur(best['Associated revenue (€)'])}; MQLs {best['MQLs']}; won deals {best['Won deals']}."},
        {"id": "I6", "text": f"Lowest-contribution campaign {worst['Campaign']} ({worst['Objective']}): indicative contribution {_eur(worst['Indicative contribution (€)'])}; spend {_eur(worst['Spend (€)'])}; associated revenue {_eur(worst['Associated revenue (€)'])}; MQLs {worst['MQLs']}; won deals {worst['Won deals']}."},
    ]
