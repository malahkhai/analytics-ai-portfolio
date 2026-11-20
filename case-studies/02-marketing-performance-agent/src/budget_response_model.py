"""First-stage budget-response calibration from synthetic historical campaign data.

Fits spend associations for ecommerce purchases and marketing lead counts using
first 150 dates; validates on final 30 dates. NOT a causal incrementality model.
Salesforce-style CRM funnel figures are reported separately as retrospective
cohort outcomes, not same-month revenue or fitted spend-response forecasts.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

MIN_ELASTICITY = {"purchases": 0.25, "leads": 0.50}
MAX_ELASTICITY = 1.00
OUTCOMES = ("purchases", "leads")


def read_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _features(row: dict, outcome: str) -> tuple[float, float, float, float]:
    if outcome not in OUTCOMES:
        raise ValueError(f"Unsupported outcome: {outcome}")
    spend = float(row["actual_spend_eur"])
    seasonal_control = (
        float(row["seasonality_index"])
        * float(row["market_demand_index"])
        / float(row["competitor_pressure_index"])
    )
    count = float(row[outcome])
    if spend <= 0 or seasonal_control <= 0 or count < 0:
        raise ValueError("Spend/control must be positive; outcome nonnegative")
    log_spend = math.log(spend)
    promotion = float(row["promotion_flag"])
    adjusted_log_count = math.log(count + 0.5) - math.log(seasonal_control)
    return log_spend, promotion, adjusted_log_count, seasonal_control


def fit_campaign_response(train_rows: list[dict], outcome: str) -> dict:
    """Bounded log-spend elasticity fit with promotion and demand controls.

    Uses no holdout rows, campaign labels, or generator's latent coefficients.
    Fits an association for scenario analysis, not causal lift.
    """
    if len(train_rows) < 30:
        raise ValueError("At least 30 training observations required")
    features = [_features(row, outcome) for row in train_rows]
    n = len(features)
    mean_x = sum(x for x, _, _, _ in features) / n
    mean_p = sum(p for _, p, _, _ in features) / n
    mean_y = sum(y for _, _, y, _ in features) / n
    xx = sum((x - mean_x) ** 2 for x, _, _, _ in features)
    pp = sum((p - mean_p) ** 2 for _, p, _, _ in features)
    xp = sum((x - mean_x) * (p - mean_p) for x, p, _, _ in features)
    xy = sum((x - mean_x) * (y - mean_y) for x, _, y, _ in features)
    py = sum((p - mean_p) * (y - mean_y) for _, p, y, _ in features)
    determinant = xx * pp - xp * xp
    if determinant > 1e-8:
        elasticity = (xy * pp - py * xp) / determinant
        promo_lift_log = (py * xx - xy * xp) / determinant
    else:
        elasticity = xy / xx if xx > 1e-8 else 0.75
        promo_lift_log = 0.0

    elasticity = _clamp(elasticity, MIN_ELASTICITY[outcome], MAX_ELASTICITY)
    promo_lift_log = _clamp(promo_lift_log, -0.4, 0.4)
    fitted_denominator = sum(
        control * math.exp(elasticity * x + promo_lift_log * promotion)
        for x, promotion, _, control in features
    )
    scale = sum(float(r[outcome]) for r in train_rows) / fitted_denominator
    return {"elasticity": elasticity, "promo_log_effect": promo_lift_log, "scale": scale}


def predicted_daily(row: dict, outcome: str, fit: dict, spend_override: float | None = None) -> float:
    """Expected daily count under modeled spend (not observed incremental lift)."""
    x, promotion, _, control = _features(row, outcome)
    if spend_override is not None:
        if spend_override <= 0:
            raise ValueError("Proposed spend must be positive")
        x = math.log(spend_override)
    return max(
        0.0,
        fit["scale"] * control * math.exp(
            fit["elasticity"] * x + fit["promo_log_effect"] * promotion
        ),
    )


def build_report(daily: list[dict], crm_leads: list[dict], crm_opps: list[dict]) -> dict:
    by_campaign = defaultdict(list)
    for row in daily:
        by_campaign[row["campaign_id"]].append(row)
    if len(by_campaign) != 30:
        raise ValueError(f"Expected 30 campaigns, got {len(by_campaign)}")
    dates = sorted({row["date"] for row in daily})
    if len(dates) != 180:
        raise ValueError(f"Expected 180 unique dates, got {len(dates)}")
    train_dates, holdout_dates = set(dates[:150]), set(dates[150:])
    by_channel = defaultdict(lambda: {
        "purchases": {"observed": 0.0, "predicted": 0.0, "sum_campaign_absolute_error": 0.0},
        "leads": {"observed": 0.0, "predicted": 0.0, "sum_campaign_absolute_error": 0.0},
    })
    fits = {}
    for cid, rows in sorted(by_campaign.items()):
        train = [r for r in rows if r["date"] in train_dates]
        holdout = [r for r in rows if r["date"] in holdout_dates]
        if len(train) != 150 or len(holdout) != 30:
            raise ValueError(f"Missing campaign-day observations for {cid}")
        channel = rows[0]["channel"]
        fits[cid] = {"channel": channel, "objective": rows[0]["objective"]}
        for outcome in OUTCOMES:
            fit = fit_campaign_response(train, outcome)
            actual = sum(float(r[outcome]) for r in holdout)
            estimate = sum(predicted_daily(r, outcome, fit) for r in holdout)
            bucket = by_channel[channel][outcome]
            bucket["observed"] += actual
            bucket["predicted"] += estimate
            bucket["sum_campaign_absolute_error"] += abs(actual - estimate)
            fits[cid][outcome] = {k: round(v, 6) for k, v in fit.items()}
    for metrics in by_channel.values():
        for outcome in OUTCOMES:
            b = metrics[outcome]
            b["campaign_aggregate_wape_pct"] = round(
                100 * b["sum_campaign_absolute_error"] / b["observed"], 2
            ) if b["observed"] else None
            for key in ("observed", "predicted", "sum_campaign_absolute_error"):
                b[key] = round(b[key], 2)

    lead_by_id = {r["lead_id"]: r for r in crm_leads}
    if len(lead_by_id) != len(crm_leads):
        raise ValueError("Duplicate Salesforce-style CRM lead IDs")
    funnel = defaultdict(lambda: {"captured_leads": 0, "mqls": 0, "sqls": 0,
                                 "opportunities": 0, "closed_won": 0,
                                 "crm_booked_gross_profit_eur": 0.0})
    for lead in crm_leads:
        ch = lead["channel"]
        funnel[ch]["captured_leads"] += 1
        funnel[ch]["mqls"] += bool(lead["mql_date"])
        funnel[ch]["sqls"] += bool(lead["sql_date"])
    for opp in crm_opps:
        lead = lead_by_id.get(opp["lead_id"])
        if lead is None or lead["campaign_id"] != opp["campaign_id"]:
            raise ValueError(f"Invalid CRM opportunity link: {opp['opportunity_id']}")
        ch = opp["channel"]
        funnel[ch]["opportunities"] += 1
        funnel[ch]["closed_won"] += opp["stage"] == "Closed Won"
        funnel[ch]["crm_booked_gross_profit_eur"] += float(opp["booked_gross_profit_eur"])
    for ch, b in funnel.items():
        b["booked_profit_per_captured_lead_eur"] = round(
            b["crm_booked_gross_profit_eur"] / b["captured_leads"], 2
        ) if b["captured_leads"] else None
        b["crm_booked_gross_profit_eur"] = round(b["crm_booked_gross_profit_eur"], 2)

    return {
        "agent": "Marketing Performance Agent",
        "stage": "response_model_calibration_only",
        "training": [dates[0], dates[149]],
        "holdout": [dates[150], dates[-1]],
        "assumptions": [
            "Synthetic data; modeled spend association is not causal incremental impact",
            "Purchase and marketing-lead counts have separately fitted bounded response curves",
            "Salesforce-style CRM funnel is retrospective and is NOT a same-month revenue forecast",
            "No budget recommendations or incremental revenue projections calculated yet",
        ],
        "channel_holdout": dict(sorted(by_channel.items())),
        "salesforce_style_crm_funnel": dict(sorted(funnel.items())),
        "campaign_fits": fits,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    d = root / "data"
    report = build_report(
        read_rows(d / "campaign_daily.csv"),
        read_rows(d / "crm_leads.csv"),
        read_rows(d / "crm_opportunities.csv"),
    )
    target = root / "outputs" / "response_calibration.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("RESPONSE MODEL — HELD-OUT VALIDATION (30 DAYS)")
    print("Channel                  Purchase WAPE   Lead WAPE")
    print("---------------------------------------------------")
    for channel, metrics in report["channel_holdout"].items():
        pw = metrics["purchases"]["campaign_aggregate_wape_pct"]
        lw = metrics["leads"]["campaign_aggregate_wape_pct"]
        print(f"{channel:24} {pw:>8.2f}% {lw:>11.2f}%")
    print("\nSALESFORCE-STYLE CRM — DESCRIPTIVE COHORT COUNTS")
    print("Channel                  Captured  Opps  Won  Booked GP EUR")
    print("--------------------------------------------------------------")
    for channel, metrics in report["salesforce_style_crm_funnel"].items():
        print(f"{channel:24} {metrics['captured_leads']:>8} "
              f"{metrics['opportunities']:>5} {metrics['closed_won']:>4} "
              f"{metrics['crm_booked_gross_profit_eur']:>14,.2f}")
    print("\nSaved:", target)
    print("Budget forecasts calculated: NO")


if __name__ == "__main__":
    main()
