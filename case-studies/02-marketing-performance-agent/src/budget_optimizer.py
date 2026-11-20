"""Objective-specific *heuristic* allocation of a shared synthetic marketing budget.

Uses the same calibrated campaign response curves as budget_scenarios.py.
No causal incrementality, uncertainty bands, or global-optimum guarantee.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from src.budget_response_model import predicted_daily, read_rows
from src.budget_scenarios import CENT, WINDOW_DAYS, _cent, _money, simulate

OBJECTIVES = ("contribution", "revenue", "purchases", "qualified_leads")


def _prepare_curves(campaigns, daily, leads, opps, calibration, baseline_report):
    """Build constant-context spend curves matching the existing simulator."""
    daily_by_id = defaultdict(list)
    for row in daily:
        daily_by_id[row["campaign_id"]].append(row)
    leads_by_id = defaultdict(list)
    lead_to_cid = {}
    for lead in leads:
        leads_by_id[lead["campaign_id"]].append(lead)
        lead_to_cid[lead["lead_id"]] = lead["campaign_id"]
    opps_by_id = defaultdict(list)
    for opp in opps:
        if lead_to_cid.get(opp["lead_id"]) != opp["campaign_id"]:
            raise ValueError("Opportunity/lead mismatch")
        opps_by_id[opp["campaign_id"]].append(opp)

    baseline_by_id = {r["campaign_id"]: r for r in baseline_report["campaign_scenarios"]}
    curves = {}
    for camp in campaigns:
        cid = camp["campaign_id"]
        rows = sorted(daily_by_id[cid], key=lambda r: r["date"])
        if len(rows) != 180:
            raise ValueError(f"Incomplete history: {cid}")
        scenario_period = rows[-WINDOW_DAYS:]
        train = rows[:150]
        baseline = float(Decimal(baseline_by_id[cid]["baseline_budget_eur"]))
        max_extra = Decimal(baseline_by_id[cid]["headroom_eur"])
        # Stay inside the highest *training-period* daily spend by default.
        # The existing simulator may flag extrapolation but does not forbid it.
        max_train_daily = max(_money(row["actual_spend_eur"]) for row in train)
        safe_extra = max(
            Decimal("0.00"),
            max_train_daily * WINDOW_DAYS
            - Decimal(baseline_by_id[cid]["baseline_budget_eur"]),
        )
        max_extra = min(max_extra, _cent(safe_extra))
        train_orders = sum(int(row["purchases"]) for row in train)
        train_revenue = sum((_money(row["attributed_revenue_eur"]) for row in train), Decimal("0"))
        rev_per_purchase = (
            float(train_revenue / train_orders)
            if train_orders
            else float(camp["avg_order_value_eur"])
        )
        total_spend = sum(float(row["actual_spend_eur"]) for row in rows)
        total_fees = sum(float(row["variable_platform_fee_eur"]) for row in rows)
        total_leads = sum(int(row["leads"]) for row in rows)
        mql_count = sum(bool(lead["mql_date"]) for lead in leads_by_id[cid])
        won_revenue = sum(float(opp["closed_won_revenue_eur"]) for opp in opps_by_id[cid])
        booked_gp = sum(float(opp["booked_gross_profit_eur"]) for opp in opps_by_id[cid])
        fits = calibration["campaign_fits"][cid]
        response = {}
        for outcome in ("purchases", "leads"):
            fit = fits[outcome]
            # The fitted form is K * spend^elasticity for a fixed context.
            # Evaluating at spend=1 yields K; no training data or future targets used.
            k = sum(predicted_daily(row, outcome, fit, 1.0) for row in scenario_period)
            response[outcome] = (k, fit["elasticity"])
        curves[cid] = {
            "baseline_daily": baseline / WINDOW_DAYS,
            "headroom": max_extra,
            "response": response,
            "revenue_per_purchase": rev_per_purchase,
            "gross_margin": float(camp["gross_margin_rate"]),
            "platform_fee_per_euro": total_fees / total_spend if total_spend else 0.0,
            "crm_won_revenue_per_marketing_lead": won_revenue / total_leads if total_leads else 0.0,
            "crm_booked_profit_per_marketing_lead": booked_gp / total_leads if total_leads else 0.0,
            "mqls_per_marketing_lead": mql_count / total_leads if total_leads else 0.0,
        }
    return curves


def _score(curve: dict, additional: Decimal, objective: str) -> float:
    base = curve["baseline_daily"]
    revised = base + float(additional) / WINDOW_DAYS
    responses = {}
    for outcome, (coefficient, elasticity) in curve["response"].items():
        responses[outcome] = max(0.0, coefficient * (revised ** elasticity - base ** elasticity))
    purchases, leads = responses["purchases"], responses["leads"]
    if objective == "purchases":
        return purchases
    if objective == "qualified_leads":
        return leads * curve["mqls_per_marketing_lead"]
    if objective == "revenue":
        return (purchases * curve["revenue_per_purchase"]
                + leads * curve["crm_won_revenue_per_marketing_lead"])
    if objective == "contribution":
        return (purchases * curve["revenue_per_purchase"] * curve["gross_margin"]
                + leads * curve["crm_booked_profit_per_marketing_lead"]
                - float(additional) * (1 + curve["platform_fee_per_euro"]))
    raise ValueError(f"Unsupported objective: {objective}")


def optimize(
    campaigns: list[dict],
    daily: list[dict],
    crm_leads: list[dict],
    crm_opps: list[dict],
    calibration: dict,
    extra_budget_eur="50000.00",
    eligible_channels: list[str] | None = None,
    objective: str = "contribution",
    step_eur="100.00",
) -> dict:
    """Approximate marginal-gain optimizer; may leave unprofitable cash unspent.

    This is a discrete greedy heuristic over concave fitted response curves.
    It is not proof of a globally optimal plan or of causal returns.
    """
    if objective not in OBJECTIVES:
        raise ValueError(f"Objective must be one of: {', '.join(OBJECTIVES)}")
    budget, step = _money(extra_budget_eur), _money(step_eur)
    if budget < 0 or budget != _cent(budget):
        raise ValueError("Budget must be nonnegative euros and cents")
    if step < Decimal("1.00") or step != _cent(step):
        raise ValueError("Step must be at least EUR 1.00, in cents")
    if math.ceil(float(budget / step)) > 10000:
        raise ValueError("Too many optimization steps; use a larger step")
    channels = sorted({c["channel"] for c in campaigns})
    eligible = channels if eligible_channels is None else list(eligible_channels)
    # Existing simulator performs full data, calibration, and channel validation.
    baseline_report = simulate(
        campaigns, daily, crm_leads, crm_opps, calibration,
        "0.00", eligible,
    )
    curves = _prepare_curves(
        campaigns, daily, crm_leads, crm_opps, calibration, baseline_report,
    )
    allocation = {cid: Decimal("0.00") for cid in curves}
    remaining = budget
    while remaining > 0:
        best_id, best_per_euro, best_increment = None, -math.inf, Decimal("0.00")
        for cid in sorted(curves):
            curve = curves[cid]
            available = curve["headroom"] - allocation[cid]
            increment = min(step, remaining, available)
            if increment <= 0:
                continue
            gain = (_score(curve, allocation[cid] + increment, objective)
                    - _score(curve, allocation[cid], objective))
            gain_per_euro = gain / float(increment)
            # Stable campaign-id tie break by sorted iteration order.
            if gain_per_euro > best_per_euro + 1e-12:
                best_id, best_per_euro, best_increment = cid, gain_per_euro, increment
        if best_id is None or (objective == "contribution" and best_per_euro <= 0):
            break
        allocation[best_id] += best_increment
        remaining -= best_increment

    report = simulate(
        campaigns, daily, crm_leads, crm_opps, calibration,
        budget, eligible, campaign_allocations_eur=allocation,
    )
    report["allocation_method"] = "objective_driven_discrete_greedy_marginal_v01"
    report["optimization_objective"] = objective
    report["optimization_step_eur"] = str(step)
    report["training_spend_extrapolation_policy"] = "blocked_by_default_for_optimizer"
    report["allocation_note"] = (
        "Approximate, campaign-level marginal gain optimization under budget ceilings "
        "and observed training spend maxima; not a guaranteed global optimum "
        "or evidence of causal marketing lift."
    )
    report["limitations"].append(
        "The optimizer uses EUR step increments and a greedy approximation; results "
        "have not been validated against a global optimum or causal incrementality."
    )
    if objective == "contribution":
        report["limitations"].append(
            "Unspent budget is allowed when no eligible campaign offers positive "
            "modeled marginal indicative contribution at the chosen step."
        )
    return report


def _metric(report: dict, objective: str):
    if objective == "contribution":
        return report["modeled_incremental_indicative_contribution_eur"]
    if objective == "revenue":
        return str(_money(report["modeled_extra_ecommerce_revenue_eur"])
                   + _money(report["modeled_eventual_crm_won_revenue_eur"]))
    if objective == "purchases":
        return f'{sum(c["modeled_extra_purchases"] for c in report["campaign_scenarios"]):.2f}'
    return f'{sum(c["modeled_extra_mqls"] for c in report["campaign_scenarios"]):.2f}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra-budget", default="50000.00")
    parser.add_argument("--channels", default=None,
                        help="Comma-separated eligible channels; defaults to all six")
    parser.add_argument("--objective", choices=OBJECTIVES, default="contribution")
    parser.add_argument("--step", default="100.00", help="Heuristic increment in EUR")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    d = root / "data"
    calibration_path = root / "outputs" / "response_calibration.json"
    if not calibration_path.exists():
        raise SystemExit("Run python -m src.budget_response_model first")
    calibration = json.loads(calibration_path.read_text(encoding="utf-8"))
    campaigns = read_rows(d / "campaigns.csv")
    daily = read_rows(d / "campaign_daily.csv")
    crm_leads = read_rows(d / "crm_leads.csv")
    crm_opps = read_rows(d / "crm_opportunities.csv")
    eligible = ([s.strip() for s in args.channels.split(",") if s.strip()]
                if args.channels is not None else None)
    proposed = optimize(campaigns, daily, crm_leads, crm_opps,
                        calibration, args.extra_budget, eligible,
                        objective=args.objective, step_eur=args.step)
    comparison = simulate(campaigns, daily, crm_leads, crm_opps,
                          calibration, args.extra_budget, eligible)
    out = root / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    (out / "optimized_budget_scenario.json").write_text(json.dumps(proposed, indent=2))
    (out / "proportional_budget_comparison.json").write_text(json.dumps(comparison, indent=2))
    print("MARKETING BUDGET — OBJECTIVE-DRIVEN HEURISTIC SCENARIO")
    print("Objective:", args.objective)
    print("Eligible channels:", ", ".join(proposed["eligible_channels"]))
    print("Requested: €" + proposed["requested_additional_budget_eur"])
    print("Allocated: €" + proposed["allocated_additional_budget_eur"])
    print("Unallocated: €" + proposed["unallocated_budget_eur"])
    print(f"\n{'Channel':24} {'Extra EUR':>13} {'Modeled contribution EUR':>25}")
    for ch in proposed["channel_scenarios"]:
        if ch["eligible"]:
            print(f'{ch["channel"]:24} {ch["additional_budget_eur"]:>13} '
                  f'{ch["modeled_incremental_indicative_contribution_eur"]:>25}')
    print("\nHEURISTIC vs PROPORTIONAL, SAME SHARED BUDGET AND ELIGIBILITY")
    print("Objective metric (heuristic):", _metric(proposed, args.objective))
    print("Objective metric (proportional):", _metric(comparison, args.objective))
    print("Indicative contribution (heuristic): €" + proposed["modeled_incremental_indicative_contribution_eur"])
    print("Indicative contribution (proportional): €" + comparison["modeled_incremental_indicative_contribution_eur"])
    print("Campaigns beyond historical training spend:", ", ".join(proposed["extrapolation_campaign_ids"]) or "None")
    print("Saved: outputs/optimized_budget_scenario.json, outputs/proportional_budget_comparison.json")
    print("CAUTION: Synthetic associated-spend model; no causal ROI, guarantee, or global optimum claim.")


if __name__ == "__main__":
    main()
