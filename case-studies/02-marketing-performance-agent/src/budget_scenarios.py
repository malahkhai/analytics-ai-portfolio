"""Transparent first budget scenario using Project 02's fitted synthetic response model.

This is a historical-context model comparison, not an experimentally identified
incremental return, a causal forecast, or a recommended optimal allocation.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from pathlib import Path

from src.budget_response_model import predicted_daily, read_rows

CENT = Decimal("0.01")
WINDOW_DAYS = 30
HISTORY_DAYS = 180


def _money(value) -> Decimal:
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("Financial inputs must be finite")
    return result


def _cent(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _str_money(value: Decimal) -> str:
    return str(_cent(value))


def _allocate_proportionally(capacities: dict[str, Decimal], budget: Decimal) -> dict[str, Decimal]:
    """Allocate to eligible campaign headroom with deterministic cent rounding."""
    if budget < 0 or budget != _cent(budget):
        raise ValueError("Budget must be a nonnegative amount in cents")
    if not capacities:
        raise ValueError("Choose at least one eligible campaign")
    if any(value < 0 or value != _cent(value) for value in capacities.values()):
        raise ValueError("Invalid campaign headroom")
    available = sum(capacities.values(), Decimal("0"))
    assigned = min(budget, available)
    if available == 0:
        return {key: Decimal("0.00") for key in capacities}
    proportions = {key: assigned * cap / available for key, cap in capacities.items()}
    allocations = {
        key: min(capacities[key], raw.quantize(CENT, rounding=ROUND_DOWN))
        for key, raw in proportions.items()
    }
    remainder_cents = int((assigned - sum(allocations.values(), Decimal("0"))) / CENT)
    priorities = sorted(
        proportions,
        key=lambda key: (-(proportions[key] - allocations[key]), key),
    )
    for key in priorities:
        if remainder_cents <= 0:
            break
        if allocations[key] + CENT <= capacities[key]:
            allocations[key] += CENT
            remainder_cents -= 1
    if remainder_cents:
        raise AssertionError("Unable to allocate remaining cents")
    assert sum(allocations.values(), Decimal("0")) == assigned
    return allocations


def simulate(
    campaigns: list[dict],
    daily: list[dict],
    crm_leads: list[dict],
    crm_opps: list[dict],
    calibration: dict,
    extra_budget_eur="50000.00",
    eligible_channels: list[str] | None = None,
    campaign_allocations_eur: dict[str, Decimal | str] | None = None,
) -> dict:
    """Pro-rata capacity allocation with modeled 30-day outcome differences.

    Uses the last 30 historical days as representative contextual controls,
    fits from calibration trained on days 1-150, and full-period average spend
    as baseline. CRM expected yields use full retrospective acquisition cohorts;
    these are eventual outcomes, not revenue expected within the next 30 days.
    """
    requested = _money(extra_budget_eur)
    if requested < 0 or requested != _cent(requested):
        raise ValueError("Additional budget must be a nonnegative euro-cent amount")
    camp_by_id = {c["campaign_id"]: c for c in campaigns}
    if len(camp_by_id) != len(campaigns) or len(campaigns) != 30:
        raise ValueError("Expected 30 unique campaign definitions")
    channels = sorted({c["channel"] for c in campaigns})
    eligible = list(channels if eligible_channels is None else eligible_channels)
    if not eligible or len(set(eligible)) != len(eligible):
        raise ValueError("Choose one or more distinct eligible channels")
    unknown = set(eligible) - set(channels)
    if unknown:
        raise ValueError(f"Unknown marketing channels: {sorted(unknown)}")
    fits = calibration.get("campaign_fits", {})
    if set(fits) != set(camp_by_id):
        raise ValueError("Calibration does not cover the 30 campaigns")
    dates = sorted({r["date"] for r in daily})
    if len(dates) != HISTORY_DAYS or len(daily) != HISTORY_DAYS * len(campaigns):
        raise ValueError("Expected 180 days per campaign")
    scenario_dates = set(dates[-WINDOW_DAYS:])
    if calibration.get("holdout") != [dates[-WINDOW_DAYS], dates[-1]]:
        raise ValueError("Calibration/representative window mismatch")

    daily_by_campaign = defaultdict(list)
    for row in daily:
        cid = row["campaign_id"]
        if cid not in camp_by_id:
            raise ValueError("Unknown campaign in daily data")
        daily_by_campaign[cid].append(row)
    captures = defaultdict(int)
    mqls = defaultdict(int)
    sqls = defaultdict(int)
    lead_to_campaign = {}
    for lead in crm_leads:
        cid = lead["campaign_id"]
        if cid not in camp_by_id or lead["lead_id"] in lead_to_campaign:
            raise ValueError("CRM lead linkage invalid")
        lead_to_campaign[lead["lead_id"]] = cid
        captures[cid] += 1
        mqls[cid] += bool(lead["mql_date"])
        sqls[cid] += bool(lead["sql_date"])
    opps_count = defaultdict(int)
    won = defaultdict(int)
    won_revenue = defaultdict(lambda: Decimal("0"))
    won_gp = defaultdict(lambda: Decimal("0"))
    for opp in crm_opps:
        cid = opp["campaign_id"]
        if lead_to_campaign.get(opp["lead_id"]) != cid:
            raise ValueError("CRM opportunity linkage invalid")
        opps_count[cid] += 1
        if opp["stage"] == "Closed Won":
            won[cid] += 1
        won_revenue[cid] += _money(opp["closed_won_revenue_eur"])
        won_gp[cid] += _money(opp["booked_gross_profit_eur"])

    context = {}
    headroom = {}
    baseline_total = Decimal("0")
    for cid, camp in camp_by_id.items():
        rows = sorted(daily_by_campaign[cid], key=lambda r: r["date"])
        if len(rows) != HISTORY_DAYS or len({r["date"] for r in rows}) != HISTORY_DAYS:
            raise ValueError(f"Incomplete daily history: {cid}")
        baseline_30d = _cent(sum((_money(r["actual_spend_eur"]) for r in rows), Decimal("0"))
                             * WINDOW_DAYS / HISTORY_DAYS)
        baseline_total += baseline_30d
        floor = _money(camp["monthly_budget_floor_eur"])
        ceiling = _money(camp["monthly_budget_ceiling_eur"])
        if baseline_30d < floor or baseline_30d > ceiling:
            raise ValueError(f"Historical average outside budget limits: {cid}")
        headroom[cid] = _cent(ceiling - baseline_30d) if camp["channel"] in eligible else Decimal("0.00")
        context[cid] = {
            "rows": rows,
            "period": [r for r in rows if r["date"] in scenario_dates],
            "baseline_30d": baseline_30d,
            "train": rows[:150],
        }
    if campaign_allocations_eur is None:
        allocation = _allocate_proportionally(headroom, requested)
    else:
        unknown_ids = set(campaign_allocations_eur) - set(camp_by_id)
        if unknown_ids:
            raise ValueError(f"Unknown campaign allocations: {sorted(unknown_ids)}")
        allocation = {
            cid: _money(campaign_allocations_eur.get(cid, "0.00"))
            for cid in camp_by_id
        }
        for cid, added in allocation.items():
            if added < 0 or added != _cent(added):
                raise ValueError(f"Invalid allocation amount for {cid}")
            if added > headroom[cid]:
                raise ValueError(f"Allocation exceeds permitted headroom for {cid}")
        if sum(allocation.values(), Decimal("0")) > requested:
            raise ValueError("Campaign allocations exceed the requested shared budget")
    allocated = sum(allocation.values(), Decimal("0"))
    campaign_results = []
    for cid, camp in sorted(camp_by_id.items()):
        ctx = context[cid]
        added = allocation[cid]
        base_daily = float(ctx["baseline_30d"] / WINDOW_DAYS)
        scenario_daily = float((ctx["baseline_30d"] + added) / WINDOW_DAYS)
        if base_daily <= 0:
            raise ValueError("No positive baseline to model")
        if fits[cid]["channel"] != camp["channel"]:
            raise ValueError("Calibration channel mismatch")
        increments = {}
        for target in ("purchases", "leads"):
            fit = fits[cid][target]
            baseline_pred = sum(predicted_daily(row, target, fit, base_daily)
                                for row in ctx["period"])
            scenario_pred = sum(predicted_daily(row, target, fit, scenario_daily)
                                for row in ctx["period"])
            delta = max(0.0, scenario_pred - baseline_pred)
            if not math.isfinite(delta):
                raise ValueError("Non-finite modeled response")
            increments[target] = delta
        train_orders = sum(int(r["purchases"]) for r in ctx["train"])
        train_revenue = sum((_money(r["attributed_revenue_eur"]) for r in ctx["train"]), Decimal("0"))
        revenue_per_order = train_revenue / train_orders if train_orders else _money(camp["avg_order_value_eur"])
        ecom_revenue = _cent(Decimal(str(increments["purchases"])) * revenue_per_order)
        ecom_gp = _cent(ecom_revenue * _money(camp["gross_margin_rate"]))
        hist_spend = sum((_money(r["actual_spend_eur"]) for r in ctx["rows"]), Decimal("0"))
        hist_fee = sum((_money(r["variable_platform_fee_eur"]) for r in ctx["rows"]), Decimal("0"))
        incremental_fees = _cent(added * hist_fee / hist_spend) if hist_spend else Decimal("0")
        historical_leads = sum(int(r["leads"]) for r in ctx["rows"])
        extra_captured = (Decimal(str(increments["leads"])) * captures[cid] / historical_leads
                          if historical_leads else Decimal("0"))
        extra_mql = extra_captured * mqls[cid] / captures[cid] if captures[cid] else Decimal("0")
        extra_sql = extra_captured * sqls[cid] / captures[cid] if captures[cid] else Decimal("0")
        extra_opps = extra_captured * opps_count[cid] / captures[cid] if captures[cid] else Decimal("0")
        extra_won = extra_captured * won[cid] / captures[cid] if captures[cid] else Decimal("0")
        crm_revenue = _cent(extra_captured * won_revenue[cid] / captures[cid]) if captures[cid] else Decimal("0")
        crm_gp = _cent(extra_captured * won_gp[cid] / captures[cid]) if captures[cid] else Decimal("0")
        incremental_contribution = ecom_gp + crm_gp - added - incremental_fees
        observed_training_max = max(float(r["actual_spend_eur"]) for r in ctx["train"])
        campaign_results.append({
            "campaign_id": cid,
            "channel": camp["channel"],
            "objective": camp["objective"],
            "baseline_budget_eur": _str_money(ctx["baseline_30d"]),
            "headroom_eur": _str_money(headroom[cid]),
            "additional_budget_eur": _str_money(added),
            "modeled_extra_purchases": round(increments["purchases"], 2),
            "modeled_extra_marketing_leads": round(increments["leads"], 2),
            "modeled_extra_crm_captured_leads": round(float(extra_captured), 2),
            "modeled_extra_mqls": round(float(extra_mql), 2),
            "modeled_extra_sqls": round(float(extra_sql), 2),
            "modeled_extra_opportunities": round(float(extra_opps), 2),
            "modeled_eventual_closed_won_deals": round(float(extra_won), 2),
            "modeled_extra_ecommerce_revenue_eur": _str_money(ecom_revenue),
            "modeled_eventual_crm_won_revenue_eur": _str_money(crm_revenue),
            "modeled_extra_ecommerce_gross_profit_eur": _str_money(ecom_gp),
            "modeled_eventual_crm_booked_gross_profit_eur": _str_money(crm_gp),
            "modeled_extra_platform_fees_eur": _str_money(incremental_fees),
            "modeled_incremental_indicative_contribution_eur": _str_money(incremental_contribution),
            "above_training_daily_spend_range": scenario_daily > observed_training_max,
        })
    channel_results = []
    for channel in channels:
        selected = [r for r in campaign_results if r["channel"] == channel]
        channel_results.append({
            "channel": channel,
            "eligible": channel in eligible,
            "additional_budget_eur": _str_money(sum((_money(r["additional_budget_eur"]) for r in selected), Decimal("0"))),
            "modeled_extra_purchases": round(sum(r["modeled_extra_purchases"] for r in selected), 2),
            "modeled_extra_marketing_leads": round(sum(r["modeled_extra_marketing_leads"] for r in selected), 2),
            "modeled_extra_ecommerce_revenue_eur": _str_money(sum((_money(r["modeled_extra_ecommerce_revenue_eur"]) for r in selected), Decimal("0"))),
            "modeled_eventual_crm_won_revenue_eur": _str_money(sum((_money(r["modeled_eventual_crm_won_revenue_eur"]) for r in selected), Decimal("0"))),
            "modeled_incremental_indicative_contribution_eur": _str_money(sum((_money(r["modeled_incremental_indicative_contribution_eur"]) for r in selected), Decimal("0"))),
        })
    return {
        "agent": "Marketing Performance Agent",
        "scenario_type": "historical_context_budget_comparison",
        "allocation_method": (
            "proportional_to_eligible_campaign_headroom_not_optimized"
            if campaign_allocations_eur is None
            else "explicit_campaign_allocation"
        ),
        "planning_period_days": WINDOW_DAYS,
        "representative_historical_context_dates": [dates[-WINDOW_DAYS], dates[-1]],
        "eligible_channels": eligible,
        "requested_additional_budget_eur": _str_money(requested),
        "allocated_additional_budget_eur": _str_money(allocated),
        "unallocated_budget_eur": _str_money(requested - allocated),
        "historical_average_30_day_baseline_spend_eur": _str_money(baseline_total),
        "modeled_extra_ecommerce_revenue_eur": _str_money(sum((_money(r["modeled_extra_ecommerce_revenue_eur"]) for r in campaign_results), Decimal("0"))),
        "modeled_eventual_crm_won_revenue_eur": _str_money(sum((_money(r["modeled_eventual_crm_won_revenue_eur"]) for r in campaign_results), Decimal("0"))),
        "modeled_incremental_indicative_contribution_eur": _str_money(sum((_money(r["modeled_incremental_indicative_contribution_eur"]) for r in campaign_results), Decimal("0"))),
        "extrapolation_campaign_ids": [r["campaign_id"] for r in campaign_results if r["additional_budget_eur"] != "0.00" and r["above_training_daily_spend_range"]],
        "channel_scenarios": channel_results,
        "campaign_scenarios": campaign_results,
        "limitations": [
            "All data are synthetic; spend-response relationships are observational associations, not measured causal effects.",
            (
                "Budget allocation is proportional to available capacity, NOT optimized for a business objective."
                if campaign_allocations_eur is None
                else "Budget allocation supplied explicitly by a separate planner; this scenario engine does not validate optimality."
            ),
            "Uses last 30 historical days as scenario context, not observed future dates or predicted future seasonality.",
            "Marginal responses may be unreliable beyond spend levels observed during training.",
            "Salesforce funnel yields are retrospective lead-cohort assumptions; projected B2B revenue and booked gross profit are eventual outcomes, NOT 30-day booked sales.",
            "Salesforce-related selling costs and other overhead are excluded from indicative contribution.",
            "No uncertainty interval, attribution correction, or experimentally identified lift is provided yet.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra-budget", default="50000.00", help="Shared total extra budget, EUR")
    parser.add_argument("--channels", default="Affiliate,Online Video,Paid Search,Paid Social,Programmatic Display,Retail Media",
                        help="Comma-separated eligible channel names")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    d = root / "data"
    calibration_file = root / "outputs" / "response_calibration.json"
    if not calibration_file.exists():
        raise SystemExit("Run python -m src.budget_response_model before running a scenario")
    calibration = json.loads(calibration_file.read_text(encoding="utf-8"))
    result = simulate(
        read_rows(d / "campaigns.csv"),
        read_rows(d / "campaign_daily.csv"),
        read_rows(d / "crm_leads.csv"),
        read_rows(d / "crm_opportunities.csv"),
        calibration,
        args.extra_budget,
        [s.strip() for s in args.channels.split(",") if s.strip()],
    )
    output = root / "outputs" / "budget_scenario.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("SHARED MARKETING BUDGET SCENARIO — NOT AN OPTIMIZED RECOMMENDATION")
    print("Selected channels:", ", ".join(result["eligible_channels"]))
    print("Requested additional budget: €" + result["requested_additional_budget_eur"])
    print("Allocated additional budget: €" + result["allocated_additional_budget_eur"])
    print("Unallocated budget: €" + result["unallocated_budget_eur"])
    print("\nCHANNEL       EXTRA BUDGET   ECOM REVENUE   EVENTUAL CRM WON REVENUE   INDICATIVE CONTRIBUTION")
    for ch in result["channel_scenarios"]:
        if not ch["eligible"]:
            continue
        print(f"{ch['channel']:21} €{_money(ch['additional_budget_eur']):>10,.2f} "
              f"€{_money(ch['modeled_extra_ecommerce_revenue_eur']):>11,.2f} "
              f"€{_money(ch['modeled_eventual_crm_won_revenue_eur']):>11,.2f} "
              f"€{_money(ch['modeled_incremental_indicative_contribution_eur']):>11,.2f}")
    print("\nSaved:", output)
    print("CAUTION: Historical synthetic scenario, not causal incremental ROI or a future guarantee.")
    print("CRM won revenue is an eventual cohort projection, NOT revenue booked within 30 days.")


if __name__ == "__main__":
    main()
