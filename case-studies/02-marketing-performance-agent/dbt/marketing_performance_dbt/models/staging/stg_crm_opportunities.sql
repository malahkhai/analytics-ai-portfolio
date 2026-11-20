{{ config(materialized='view') }}

select
    opportunity_id,
    lead_id,
    campaign_id,
    channel,
    objective,
    market,
    product_category,
    created_date,
    stage,
    stage_probability,
    opportunity_amount_eur,
    expected_close_date,
    actual_close_date,
    closed_won_revenue_eur,
    booked_gross_profit_eur,
    weighted_open_pipeline_eur,
    lost_reason,
    snapshot_as_of_date
from {{ source('marketing_raw', 'raw_crm_opportunities') }}
