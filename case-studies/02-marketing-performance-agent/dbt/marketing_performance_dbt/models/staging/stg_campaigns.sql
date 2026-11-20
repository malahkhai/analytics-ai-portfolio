{{ config(materialized='view') }}

select
    campaign_id,
    campaign_name,
    channel,
    objective,
    market,
    product_category,
    avg_order_value_eur,
    gross_margin_rate,
    planned_daily_budget_eur,
    monthly_budget_floor_eur,
    monthly_budget_ceiling_eur,
    start_date,
    end_date
from {{ source('marketing_raw', 'raw_campaigns') }}
