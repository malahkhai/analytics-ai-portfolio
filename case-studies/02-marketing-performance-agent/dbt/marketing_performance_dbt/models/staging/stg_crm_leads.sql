{{ config(materialized='view') }}

select
    lead_id,
    acquired_date,
    campaign_id,
    channel,
    objective,
    market,
    product_category,
    lead_type,
    capture_basis,
    qualification_score,
    lifecycle_stage,
    mql_date,
    sql_date,
    opportunity_id
from {{ source('marketing_raw', 'raw_crm_leads') }}
