{{ config(materialized='view') }}

with marketing as (

    select
        campaign_id,
        sum(actual_spend_eur) as marketing_spend_eur,
        sum(impressions) as impressions,
        sum(clicks) as clicks,
        sum(sessions) as sessions,
        sum(leads) as marketing_leads,
        sum(crm_captured_leads) as crm_captured_leads,
        sum(purchases) as ecommerce_purchases,
        sum(attributed_revenue_eur) as ecommerce_revenue_eur,
        sum(gross_profit_eur) as ecommerce_gross_profit_eur,
        sum(variable_platform_fee_eur) as platform_fees_eur,
        sum(contribution_after_media_eur) as ecommerce_contribution_eur

    from {{ ref('stg_campaign_daily') }}
    group by campaign_id

),

crm_leads as (

    select
        campaign_id,
        count(*) as crm_leads,
        countif(mql_date is not null) as mqls,
        countif(sql_date is not null) as sqls

    from {{ ref('stg_crm_leads') }}
    group by campaign_id

),

crm_opportunities as (

    select
        campaign_id,
        count(*) as opportunities,
        countif(stage = 'Closed Won') as closed_won,
        countif(stage = 'Closed Lost') as closed_lost,
        countif(stage not in ('Closed Won', 'Closed Lost')) as open_opportunities,
        sum(closed_won_revenue_eur) as crm_won_revenue_eur,
        sum(booked_gross_profit_eur) as crm_booked_gross_profit_eur,
        sum(weighted_open_pipeline_eur) as weighted_pipeline_eur

    from {{ ref('stg_crm_opportunities') }}
    group by campaign_id

)

select
    c.campaign_id,
    c.campaign_name,
    c.channel,
    c.objective,
    c.market,
    c.product_category,

    c.monthly_budget_floor_eur,
    c.monthly_budget_ceiling_eur,

    coalesce(m.marketing_spend_eur, 0) as marketing_spend_eur,
    coalesce(m.impressions, 0) as impressions,
    coalesce(m.clicks, 0) as clicks,
    coalesce(m.sessions, 0) as sessions,
    coalesce(m.marketing_leads, 0) as marketing_leads,
    coalesce(m.crm_captured_leads, 0) as crm_captured_leads,
    coalesce(m.ecommerce_purchases, 0) as ecommerce_purchases,

    coalesce(m.ecommerce_revenue_eur, 0) as ecommerce_revenue_eur,
    coalesce(m.ecommerce_gross_profit_eur, 0) as ecommerce_gross_profit_eur,
    coalesce(m.platform_fees_eur, 0) as platform_fees_eur,
    coalesce(m.ecommerce_contribution_eur, 0) as ecommerce_contribution_eur,

    coalesce(m.ecommerce_revenue_eur, 0)
        + coalesce(o.crm_won_revenue_eur, 0)
        as combined_marketing_associated_revenue_eur,

    coalesce(m.ecommerce_contribution_eur, 0)
        + coalesce(o.crm_booked_gross_profit_eur, 0)
        as indicative_combined_contribution_eur,

    safe_divide(
        m.ecommerce_revenue_eur,
        m.marketing_spend_eur
    ) as ecommerce_roas,

    coalesce(l.crm_leads, 0) as crm_leads,
    coalesce(l.mqls, 0) as mqls,
    coalesce(l.sqls, 0) as sqls,

    coalesce(o.opportunities, 0) as opportunities,
    coalesce(o.closed_won, 0) as closed_won,
    coalesce(o.closed_lost, 0) as closed_lost,
    coalesce(o.open_opportunities, 0) as open_opportunities,
    coalesce(o.crm_won_revenue_eur, 0) as crm_won_revenue_eur,
    coalesce(o.crm_booked_gross_profit_eur, 0) as crm_booked_gross_profit_eur,
    coalesce(o.weighted_pipeline_eur, 0) as weighted_pipeline_eur

from {{ ref('stg_campaigns') }} c

left join marketing m
    on c.campaign_id = m.campaign_id

left join crm_leads l
    on c.campaign_id = l.campaign_id

left join crm_opportunities o
    on c.campaign_id = o.campaign_id
