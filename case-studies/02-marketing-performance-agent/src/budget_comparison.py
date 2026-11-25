"""Compare manual, heuristic, and capacity-proportional budget allocations.

All three plans use the same campaign ceiling and observed-training-spend
limits, so their spend-range assumptions are consistent. The results remain
synthetic observational scenarios, not causal ROI estimates.
"""
from __future__ import annotations

import argparse
import json
from decimal import Decimal, ROUND_DOWN
from pathlib import Path

from src.budget_optimizer import OBJECTIVES, _metric, _prepare_curves, optimize
from src.budget_response_model import read_rows
from src.budget_scenarios import _allocate_proportionally, _cent, _money, simulate


def _eligible_channels(campaigns, channel_names):
    available = sorted({c["channel"] for c in campaigns})
    eligible = available if channel_names is None else list(channel_names)
    if not eligible or len(set(eligible)) != len(eligible):
        raise ValueError("Select one or more distinct eligible channels")
    unknown = set(eligible) - set(available)
    if unknown:
        raise ValueError(f"Unknown eligible channels: {sorted(unknown)}")
    return eligible


def _safe_headroom(campaigns, daily, leads, opportunities, calibration, eligible):
    baseline = simulate(campaigns, daily, leads, opportunities, calibration, "0.00", eligible)
    curves = _prepare_curves(campaigns, daily, leads, opportunities, calibration, baseline)
    return {c["campaign_id"]: curves[c["campaign_id"]]["headroom"]
            for c in campaigns if c["channel"] in eligible}


def channel_safe_capacities(
    campaigns,
    daily,
    leads,
    opportunities,
    calibration,
    eligible_channels,
):
    """Return each eligible channel's safe incremental budget capacity.

    Capacities are derived from the same campaign headroom
    calculations used by the budget comparison engine.

    Values are Decimal EUR amounts, not hardcoded UI limits.
    """
    eligible = _eligible_channels(
        campaigns,
        eligible_channels,
    )

    headroom = _safe_headroom(
        campaigns,
        daily,
        leads,
        opportunities,
        calibration,
        eligible,
    )

    capacities = {
        channel: Decimal("0.00")
        for channel in eligible
    }

    for campaign in campaigns:
        channel = campaign["channel"]

        if channel in capacities:
            campaign_id = campaign["campaign_id"]

            capacities[channel] += headroom[campaign_id]

    return capacities

def _manual_campaign_plan(campaigns, channel_allocations, safe_headroom, eligible, total_budget):
    if not isinstance(channel_allocations, dict):
        raise ValueError("Manual allocations must be an object mapping channel to EUR amount")
    if not channel_allocations:
        raise ValueError("Manual allocations must include at least one channel")
    if set(channel_allocations) - set(eligible):
        raise ValueError("Manual allocation includes an excluded or unknown channel")
    amounts = {}
    for name, value in channel_allocations.items():
        number = _money(value)
        if number < 0 or number != _cent(number):
            raise ValueError(f"Invalid manual allocation amount: {name}")
        amounts[name] = number
    if sum(amounts.values(), Decimal("0.00")) > total_budget:
        raise ValueError("Manual allocations exceed the single shared budget")

    by_channel = {}
    for c in campaigns:
        if c["channel"] in eligible:
            by_channel.setdefault(c["channel"], {})[c["campaign_id"]] = safe_headroom[c["campaign_id"]]
    output = {}
    for channel, amount in amounts.items():
        capacity = sum(by_channel[channel].values(), Decimal("0.00"))
        if amount > capacity:
            raise ValueError(
                f"{channel} manually allocated EUR {amount} but safe capacity is EUR {capacity}"
            )
        output.update(_allocate_proportionally(by_channel[channel], amount))
    return output


def _historical_mix_plan(campaigns, daily, safe_headroom, eligible, budget):
    """Preserve historical channel spend shares and leave capped funds unallocated."""
    spend = dict.fromkeys(eligible, Decimal("0"))
    capacity = dict.fromkeys(eligible, Decimal("0"))
    for row in daily:
        if row["channel"] in spend:
            spend[row["channel"]] += _money(row["actual_spend_eur"])
    for campaign in campaigns:
        channel = campaign["channel"]
        if channel in capacity:
            capacity[channel] += safe_headroom[campaign["campaign_id"]]
    total_spend = sum(spend.values())
    targets = dict.fromkeys(eligible, Decimal("0.00"))
    if total_spend:
        shares = {channel: budget * value / total_spend for channel, value in spend.items()}
        targets = {channel: share.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
                   for channel, share in shares.items()}
        extra_cents = int((budget - sum(targets.values())) * 100)
        ranked = sorted(eligible, key=lambda channel: (targets[channel] - shares[channel], channel))
        for channel in ranked[:extra_cents]:
            targets[channel] += Decimal("0.01")
    bounded = {channel: min(targets[channel], capacity[channel]) for channel in eligible}
    return _manual_campaign_plan(campaigns, bounded, safe_headroom, eligible, budget)


def _summary(report, objective):
    return {
        "allocated_additional_budget_eur": report["allocated_additional_budget_eur"],
        "unallocated_budget_eur": report["unallocated_budget_eur"],
        "objective_metric": _metric(report, objective),
        "modeled_extra_purchases": round(sum(c["modeled_extra_purchases"] for c in report["campaign_scenarios"]), 2),
        "modeled_extra_marketing_leads": round(sum(c["modeled_extra_marketing_leads"] for c in report["campaign_scenarios"]), 2),
        "modeled_extra_mqls": round(sum(c["modeled_extra_mqls"] for c in report["campaign_scenarios"]), 2),
        "modeled_extra_ecommerce_revenue_eur": report["modeled_extra_ecommerce_revenue_eur"],
        "modeled_eventual_crm_won_revenue_eur": report["modeled_eventual_crm_won_revenue_eur"],
        "modeled_incremental_indicative_contribution_eur": report["modeled_incremental_indicative_contribution_eur"],
        "extrapolation_campaign_ids": report["extrapolation_campaign_ids"],
        "channels": {row["channel"]: row["additional_budget_eur"] for row in report["channel_scenarios"]},
        "campaign_results": [
            {
                "campaign_id": row["campaign_id"],
                "channel": row["channel"],
                "objective": row["objective"],
                "additional_budget_eur": row["additional_budget_eur"],
                "modeled_incremental_indicative_contribution_eur": row["modeled_incremental_indicative_contribution_eur"],
                "modeled_extra_mqls": row["modeled_extra_mqls"],
                "modeled_extra_purchases": row["modeled_extra_purchases"],
            }
            for row in report["campaign_scenarios"]
        ],
        "channel_results": {
            row["channel"]: {
                "additional_budget_eur": row["additional_budget_eur"],
                "modeled_extra_purchases": row["modeled_extra_purchases"],
                "modeled_extra_marketing_leads": row["modeled_extra_marketing_leads"],
                "modeled_extra_ecommerce_revenue_eur": row["modeled_extra_ecommerce_revenue_eur"],
                "modeled_eventual_crm_won_revenue_eur": row["modeled_eventual_crm_won_revenue_eur"],
                "modeled_incremental_indicative_contribution_eur": row["modeled_incremental_indicative_contribution_eur"],
            }
            for row in report["channel_scenarios"]
        },
    }


def compare_allocations(campaigns, daily, crm_leads, crm_opps, calibration,
                        extra_budget_eur="50000.00", manual_channels=None,
                        eligible_channels=None, objective="contribution", step_eur="100.00",
                        *, historical_mix=False):
    """Compare manual, safe proportional, and heuristic allocations on one basis.

    manual_channels example: {"Paid Search": "30000.00", "Retail Media": "20000.00"}
    The shared budget is a maximum, not a requirement to spend money.
    """
    requested = _money(extra_budget_eur)
    if requested < 0 or requested != _cent(requested):
        raise ValueError("Budget must be nonnegative euros and cents")
    if objective not in OBJECTIVES:
        raise ValueError(f"Unknown optimization objective: {objective}")
    if manual_channels is None:
        raise ValueError("Supply a manual channel allocation mapping")
    eligible = _eligible_channels(campaigns, eligible_channels)

    safe_headroom = _safe_headroom(campaigns, daily, crm_leads, crm_opps, calibration, eligible)
    manual_campaigns = _manual_campaign_plan(campaigns, manual_channels, safe_headroom, eligible, requested)
    baseline_name = "current_mix" if historical_mix else "proportional"
    if historical_mix:
        baseline_campaigns = _historical_mix_plan(campaigns, daily, safe_headroom, eligible, requested)
    else:
        baseline_campaigns = _allocate_proportionally(safe_headroom, requested)

    manual = simulate(campaigns, daily, crm_leads, crm_opps, calibration,
                      requested, eligible, campaign_allocations_eur=manual_campaigns)
    baseline = simulate(campaigns, daily, crm_leads, crm_opps, calibration,
                        requested, eligible, campaign_allocations_eur=baseline_campaigns)
    recommended = optimize(campaigns, daily, crm_leads, crm_opps, calibration,
                           requested, eligible, objective=objective, step_eur=step_eur)

    reports = {"manual": manual, "recommended": recommended, baseline_name: baseline}
    for title, report in reports.items():
        if report["extrapolation_campaign_ids"]:
            raise AssertionError(f"{title} allocated beyond observed training spend")
        allocated = _money(report["allocated_additional_budget_eur"])
        unallocated = _money(report["unallocated_budget_eur"])
        if allocated + unallocated != requested:
            raise AssertionError(f"Shared budget does not reconcile: {title}")

    return {
        "agent": "Marketing Performance Agent",
        "scenario_type": f"manual_vs_recommended_vs_{'current_mix' if historical_mix else 'safe_proportional'}",
        "objective": objective,
        "eligible_channels": eligible,
        "requested_additional_budget_eur": str(_cent(requested)),
        "manual_channel_allocations_eur": {k: str(_cent(_money(v))) for k, v in manual_channels.items()},
        "planning_period_days": 30,
        "spend_range_policy": "all_three_scenarios_block_training_range_extrapolation",
        "summary": {name: _summary(report, objective) for name, report in reports.items()},
        "limitations": [
            "Synthetic observational response model: no causal incrementality or guaranteed outcome.",
            "Allocation within each manually chosen channel is proportional to safe campaign headroom.",
            "Heuristic recommendation is not a globally proven optimum.",
            "Salesforce revenue and gross profit represent eventual cohort outcomes, not 30-day bookings.",
            "Indicative contribution excludes unmodeled overhead, selling costs and awareness benefits.",
            "All three scenarios use the same modeled historical 30-day context, not a future calendar forecast.",
            "No uncertainty intervals are yet implemented.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra-budget", default="50000.00")
    parser.add_argument("--objective", default="contribution", choices=OBJECTIVES)
    parser.add_argument("--channels", default=None,
                        help="Comma-separated eligible paid channels; defaults to channels in manual JSON")
    parser.add_argument("--manual-file", default="scenarios/manual_50000.json")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manual_path = Path(args.manual_file)
    if not manual_path.is_absolute():
        manual_path = root / manual_path
    manual = json.loads(manual_path.read_text(encoding="utf-8"))
    if not isinstance(manual, dict):
        parser.error("Manual JSON must map channel names to allocation amounts")
    eligible = ([v.strip() for v in args.channels.split(",") if v.strip()]
                if args.channels is not None else list(manual))
    d = root / "data"
    calibration_path = root / "outputs" / "response_calibration.json"
    if not calibration_path.exists():
        raise SystemExit("Run python -m src.budget_response_model before comparing scenarios")
    output = compare_allocations(
        read_rows(d / "campaigns.csv"), read_rows(d / "campaign_daily.csv"),
        read_rows(d / "crm_leads.csv"), read_rows(d / "crm_opportunities.csv"),
        json.loads(calibration_path.read_text(encoding="utf-8")),
        args.extra_budget, manual, eligible, args.objective,
    )
    target = root / "outputs" / "budget_scenario_comparison.json"
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print("MARKETING PERFORMANCE AGENT — BUDGET COMPARISON")
    print("Objective:", output["objective"])
    print("Eligible channels:", ", ".join(output["eligible_channels"]))
    print("Shared additional budget: €" + output["requested_additional_budget_eur"])
    print(f"{'Scenario':15} {'Allocated EUR':>15} {'Objective metric':>18} {'Contribution EUR':>20}")
    for name, report in output["summary"].items():
        print(f'{name.title():15} {report["allocated_additional_budget_eur"]:>15} '
              f'{report["objective_metric"]:>18} '
              f'{report["modeled_incremental_indicative_contribution_eur"]:>20}')
    print("Extrapolation beyond training spend: NONE (all compared scenarios)")
    print("Saved:", target.relative_to(root))
    print("CAUTION: Synthetic modeled outcomes; Salesforce revenue refers to eventual cohorts.")


if __name__ == "__main__":
    main()
