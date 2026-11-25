
"""Evidence-based budget explanations without Gemini.

Uses only the existing Python scenario results.
No LLM calls, external APIs, or independent forecasting.
"""

from decimal import Decimal


OBJECTIVE_LABELS = {
    "contribution": ("indicative contribution", True),
    "revenue": ("modeled revenue", True),
    "purchases": ("modeled ecommerce purchases", False),
    "qualified_leads": ("modeled qualified leads (MQLs)", False),
}


def as_decimal(value):
    """Convert a scenario value into a precise Decimal."""
    return Decimal(str(value))


def format_value(value, currency=False):
    """Format financial amounts and modeled counts."""
    number = as_decimal(value)
    formatted = f"{number:,.2f}"
    return f"€{formatted}" if currency else formatted


def build_budget_assessment(comparison: dict) -> dict:
    """Explain the current scenario using verified Python results."""

    objective = comparison["objective"]

    if objective not in OBJECTIVE_LABELS:
        raise ValueError(f"Unsupported budget objective: {objective}")

    objective_label, is_currency = OBJECTIVE_LABELS[objective]

    scenarios = comparison["summary"]
    recommended = scenarios["recommended"]
    current_mix = "current_mix" in scenarios
    baseline = scenarios["current_mix" if current_mix else "proportional"]
    baseline_label = "current-mix benchmark" if current_mix else "proportional baseline"

    requested = as_decimal(
        comparison["requested_additional_budget_eur"]
    )
    allocated = as_decimal(
        recommended["allocated_additional_budget_eur"]
    )
    unallocated = as_decimal(
        recommended["unallocated_budget_eur"]
    )

    # Preserve the optimizer's financial reconciliation.
    if allocated + unallocated != requested:
        raise ValueError("Recommended budget does not reconcile")

    # Identify the channel receiving the largest allocation.
    channels = recommended["channels"]

    funded_channels = {
        channel: as_decimal(amount)
        for channel, amount in channels.items()
        if as_decimal(amount) > 0
    }

    if funded_channels:
        leading_channel = max(
            funded_channels,
            key=funded_channels.get,
        )

        allocation_message = (
            f"The largest allocation is "
            f"{format_value(funded_channels[leading_channel], True)} "
            f"to {leading_channel}."
        )
    else:
        allocation_message = (
            "No additional channel investment is recommended."
        )

    # Compare scenarios using the actual selected objective.
    recommended_metric = as_decimal(
        recommended["objective_metric"]
    )
    baseline_metric = as_decimal(
        baseline["objective_metric"]
    )

    difference = recommended_metric - baseline_metric

    if difference > 0:
        comparison_message = (
            f"The recommendation produces "
            f"{format_value(difference, is_currency)} more "
            f"{objective_label} than the {baseline_label}."
        )
    elif difference < 0:
        comparison_message = (
            f"The recommendation produces "
            f"{format_value(abs(difference), is_currency)} less "
            f"{objective_label} than the {baseline_label}."
        )
    else:
        comparison_message = (
            f"Both allocations produce the same modeled "
            f"{objective_label}."
        )

    days = comparison["planning_period_days"]

    key_finding = (
        f"For the selected {objective_label} objective, "
        f"the model recommends allocating "
        f"{format_value(allocated, True)} of the "
        f"{format_value(requested, True)} available budget, "
        f"leaving {format_value(unallocated, True)} unallocated. "
        f"{allocation_message}"
    )

    business_implication = (
        f"{comparison_message} "
        f"The recommendation models "
        f"{format_value(recommended['modeled_extra_purchases'])} "
        f"additional ecommerce purchases and "
        f"{format_value(recommended['modeled_extra_mqls'])} "
        f"additional MQLs. "
        f"Projected eventual CRM won revenue is "
        f"{format_value(recommended['modeled_eventual_crm_won_revenue_eur'], True)}; "
        f"this is not revenue booked within the "
        f"{days}-day planning period."
    )

    recommended_action = (
        "Review the recommended channel allocations and "
        "compare them with the manual scenarios. "
        "Validate historical response assumptions, campaign "
        "capacity and measurement quality before investing. "
        "This is a constrained heuristic using synthetic "
        "observational data, not a causal forecast or a "
        "proven global optimum."
    )

    return {
        "source": "deterministic_python",
        "key_finding": key_finding,
        "business_implication": business_implication,
        "recommended_action": recommended_action,
    }
def build_budget_assessment_from_bundle(bundle: dict) -> dict:
    """Convert a Streamlit scenario bundle into an assessment."""

    comparison = {
        "objective": bundle["objective"],
        "requested_additional_budget_eur":
            bundle["requested_additional_budget_eur"],
        "planning_period_days": bundle["planning_period_days"],
        "summary": {
            "recommended": bundle["recommended"],
            "current_mix": bundle["current_mix"],
        },
    }

    return build_budget_assessment(comparison)