{{ config(materialized='view') }}

select
    date,
    campaign_id,
    channel,
    objective,
    market,
    product_category,

    planned_daily_budget_eur,
    actual_spend_eur,

    impressions,
    estimated_reach,
    video_views,
    clicks,
    sessions,
    leads,
    purchases,

    attributed_revenue_eur,
    gross_profit_eur,
    variable_platform_fee_eur,
    contribution_after_media_eur,

    promotion_flag,
    weekday,
    seasonality_index,
    market_demand_index,
    competitor_pressure_index,
    crm_captured_leads

from {{ source('marketing_raw', 'raw_campaign_daily') }}
