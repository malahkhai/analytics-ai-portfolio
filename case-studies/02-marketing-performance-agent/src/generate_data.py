"""Reproducible synthetic campaign data for a fictional European ecommerce business.

Standard-library only; no customer data or credentials. All outcomes are synthetic,
including attribution and commercial results. Not a causal marketing dataset.
"""
from __future__ import annotations

import argparse
import csv
import math
import random

if __package__:
    from .generate_crm import CRM_LEAD_COLUMNS, CRM_OPPORTUNITY_COLUMNS, CRM_SEED, generate_crm_records
else:
    from generate_crm import CRM_LEAD_COLUMNS, CRM_OPPORTUNITY_COLUMNS, CRM_SEED, generate_crm_records
from datetime import date, timedelta
from pathlib import Path

SEED = 20261110
START_DATE = date(2026, 1, 1)
N_DAYS = 180

CHANNELS = {
    "Paid Search": ["Sales", "Sales", "Sales", "Leads", "Leads"],
    "Paid Social": ["Sales", "Sales", "Leads", "Awareness", "Awareness"],
    "Programmatic Display": ["Sales", "Leads", "Awareness", "Awareness", "Awareness"],
    "Online Video": ["Leads", "Awareness", "Awareness", "Awareness", "Awareness"],
    "Retail Media": ["Sales", "Sales", "Sales", "Sales", "Sales"],
    "Affiliate": ["Sales", "Sales", "Sales", "Sales", "Leads"],
}
# These are simulation parameters, NOT estimates from real paid media.
CHANNEL_RULES = {
    "Paid Search": (550.0, 1.15, 5.8, 950.0),
    "Paid Social": (790.0, 0.78, 4.2, 1200.0),
    "Programmatic Display": (350.0, 0.57, 2.5, 480.0),
    "Online Video": (720.0, 0.38, 1.8, 900.0),
    "Retail Media": (480.0, 1.05, 5.5, 800.0),
    "Affiliate": (360.0, 0.88, 5.2, 700.0),
}
MARKETS = ("FR", "DE", "NL", "ES")
CATEGORIES = (
    ("Fashion", 92.0, 0.56),
    ("Home & Living", 126.0, 0.49),
    ("Beauty", 65.0, 0.62),
    ("Sports & Fitness", 105.0, 0.53),
    ("Electronics", 176.0, 0.32),
)
CAMPAIGN_COLUMNS = [
    "campaign_id", "campaign_name", "channel", "objective", "market", "product_category",
    "avg_order_value_eur", "gross_margin_rate", "planned_daily_budget_eur",
    "monthly_budget_floor_eur", "monthly_budget_ceiling_eur", "start_date", "end_date",
]
DAILY_COLUMNS = [
    "date", "campaign_id", "channel", "objective", "market", "product_category",
    "planned_daily_budget_eur", "actual_spend_eur", "impressions", "estimated_reach",
    "video_views", "clicks", "sessions", "leads", "purchases",
    "attributed_revenue_eur", "gross_profit_eur", "variable_platform_fee_eur",
    "contribution_after_media_eur", "promotion_flag", "weekday", "seasonality_index",
    "market_demand_index", "competitor_pressure_index", "crm_captured_leads",
]


def money(value: float) -> str:
    return f"{value:.2f}"


def count(rng: random.Random, mean: float, limit: int | None = None) -> int:
    """Nonnegative count with stochastic observation variation."""
    n = max(0, round(rng.gauss(max(0.0, mean), math.sqrt(max(1.0, mean)) * 0.75)))
    return min(n, limit) if limit is not None else n


def campaign_records() -> list[dict]:
    rows: list[dict] = []
    for channel_index, (channel, objectives) in enumerate(CHANNELS.items()):
        base_daily, _, _, _ = CHANNEL_RULES[channel]
        for k, objective in enumerate(objectives):
            index = channel_index * 5 + k
            category_name, aov, margin = CATEGORIES[(index + k) % len(CATEGORIES)]
            planned = round(base_daily * (0.67 + k * 0.19), 2)
            rows.append({
                "campaign_id": f"C{index + 1:03d}",
                "campaign_name": f"{channel} | {objective} | {(index % len(MARKETS)) + 1:02d}",
                "channel": channel,
                "objective": objective,
                "market": MARKETS[index % len(MARKETS)],
                "product_category": category_name,
                "avg_order_value_eur": money(aov * (0.92 + (index % 3) * 0.07)),
                "gross_margin_rate": money(margin),
                "planned_daily_budget_eur": money(planned),
                "monthly_budget_floor_eur": money(planned * 30 * 0.50),
                "monthly_budget_ceiling_eur": money(planned * 30 * 1.75),
                "start_date": START_DATE.isoformat(),
                "end_date": (START_DATE + timedelta(days=N_DAYS - 1)).isoformat(),
            })
    return rows


def daily_records(campaigns: list[dict], rng: random.Random) -> list[dict]:
    results: list[dict] = []
    objective_quality = {"Sales": 1.0, "Leads": 0.43, "Awareness": 0.15}
    objective_leads = {"Sales": 0.26, "Leads": 1.0, "Awareness": 0.12}
    for day in range(N_DAYS):
        current = START_DATE + timedelta(days=day)
        weekend = current.weekday() >= 5
        seasonality = 1.0 + 0.11 * math.sin(day * math.pi / 25)
        promotion = int(day % 41 in (7, 8, 9, 10))
        market_demand = 1.0 + 0.07 * math.cos(day * math.pi / 18)
        competitor_pressure = 1.0 + 0.09 * math.sin(day * math.pi / 13 + 0.8)
        for i, campaign in enumerate(campaigns):
            channel = campaign["channel"]
            objective = campaign["objective"]
            _, cpc, purchase_eff, saturation = CHANNEL_RULES[channel]
            planned = float(campaign["planned_daily_budget_eur"])
            # Variation across days makes a future statistical response model possible.
            demand_factor = seasonality * market_demand / competitor_pressure
            flighting = 0.84 if weekend and channel in ("Paid Search", "Affiliate") else 1.08 if weekend else 1.0
            weekly_wave = 1 + 0.14 * math.sin(day / 12 + i / 3)
            spend = max(0.0, planned * flighting * weekly_wave * rng.uniform(0.80, 1.22))
            spend = round(spend, 2)
            market_cpc = cpc * (0.89 + 0.05 * (i % 5))
            clicks = count(rng, spend / max(0.15, market_cpc))
            impressions = max(clicks, count(rng, clicks / (0.047 if channel == "Paid Search" else 0.017)))
            sessions = count(rng, clicks * (0.73 if channel == "Online Video" else 0.87), clicks)
            # The latent paid-response curve has diminishing returns (saturation).
            response = (spend / 100) * purchase_eff / (1 + spend / (saturation * (0.80 + i % 4 * 0.12)))
            response *= objective_quality[objective] * demand_factor * (1.22 if promotion else 1.0)
            purchases = count(rng, response, sessions)
            leads_mean = (spend / 100) * (3.7 if channel != "Online Video" else 2.6)
            leads_mean *= objective_leads[objective] * demand_factor * (1.15 if promotion else 1.0)
            leads = count(rng, leads_mean, sessions)
            avg_order = float(campaign["avg_order_value_eur"])
            revenue = round(purchases * avg_order * (0.94 if promotion else 1.0) * rng.uniform(0.94, 1.06), 2)
            gross_profit = round(revenue * float(campaign["gross_margin_rate"]), 2)
            fee_rate = 0.04 if channel in ("Paid Search", "Retail Media") else 0.055
            fees = round(spend * fee_rate, 2)
            contribution = round(gross_profit - spend - fees, 2)
            estimated_reach = ""
            if channel in ("Paid Social", "Programmatic Display", "Online Video"):
                # Daily campaign reach is not unique across days/campaigns; do not sum as people.
                estimated_reach = count(rng, impressions / (1.6 if channel == "Online Video" else 1.85), impressions)
            video_views = count(rng, impressions * 0.19, impressions) if channel == "Online Video" else ""
            results.append({
                "date": current.isoformat(), "campaign_id": campaign["campaign_id"],
                "channel": channel, "objective": objective, "market": campaign["market"],
                "product_category": campaign["product_category"],
                "planned_daily_budget_eur": campaign["planned_daily_budget_eur"],
                "actual_spend_eur": money(spend), "impressions": impressions,
                "estimated_reach": estimated_reach, "video_views": video_views,
                "clicks": clicks, "sessions": sessions, "leads": leads,
                "purchases": purchases, "attributed_revenue_eur": money(revenue),
                "gross_profit_eur": money(gross_profit),
                "variable_platform_fee_eur": money(fees),
                "contribution_after_media_eur": money(contribution),
                "promotion_flag": promotion, "weekday": current.strftime("%A"),
                "seasonality_index": f"{seasonality:.4f}",
                "market_demand_index": f"{market_demand:.4f}",
                "competitor_pressure_index": f"{competitor_pressure:.4f}",
            })
    return results


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def generate(out_dir: Path) -> tuple[int, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    campaign_rows = campaign_records()
    daily_rows = daily_records(campaign_rows, random.Random(SEED))
    crm_leads, crm_opportunities = generate_crm_records(
        campaign_rows, daily_rows, random.Random(CRM_SEED)
    )
    write_csv(out_dir / "campaigns.csv", CAMPAIGN_COLUMNS, campaign_rows)
    write_csv(out_dir / "campaign_daily.csv", DAILY_COLUMNS, daily_rows)
    write_csv(out_dir / "crm_leads.csv", CRM_LEAD_COLUMNS, crm_leads)
    write_csv(out_dir / "crm_opportunities.csv", CRM_OPPORTUNITY_COLUMNS, crm_opportunities)
    return len(campaign_rows), len(daily_rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parents[1] / "data")
    args = parser.parse_args()
    nc, nd = generate(args.out_dir)
    print(f"Generated {nc} synthetic campaigns and {nd:,} campaign-day rows in {args.out_dir}")
    import csv
    with (args.out_dir / "crm_leads.csv").open(newline="", encoding="utf-8") as f:
        crm_lead_count = sum(1 for _ in csv.DictReader(f))
    with (args.out_dir / "crm_opportunities.csv").open(newline="", encoding="utf-8") as f:
        crm_opportunity_count = sum(1 for _ in csv.DictReader(f))
    print(f"Generated {crm_lead_count:,} synthetic CRM-captured leads and "
          f"{crm_opportunity_count:,} linked CRM opportunities")
    print(f"Seeds: marketing={SEED}, CRM={CRM_SEED} | "
          f"Period: {START_DATE} through {START_DATE + timedelta(days=N_DAYS - 1)}")
