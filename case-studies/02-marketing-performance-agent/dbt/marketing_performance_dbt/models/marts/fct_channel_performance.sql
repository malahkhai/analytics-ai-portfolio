{{ config(materialized='view') }}

with channel_totals as (

    select
        channel,
        count(*) as campaigns,

        sum(marketing_spend_eur) as marketing_spend_eur,
        sum(impressions) as impressions,
        sum(clicks) as clicks,
        sum(sessions) as sessions,
        sum(marketing_leads) as marketing_leads,
        sum(ecommerce_purchases) as ecommerce_purchases,

        sum(ecommerce_revenue_eur) as ecommerce_revenue_eur,
        sum(ecommerce_gross_profit_eur) as ecommerce_gross_profit_eur,
        sum(platform_fees_eur) as platform_fees_eur,
        sum(ecommerce_contribution_eur) as ecommerce_contribution_eur,

        sum(crm_leads) as crm_leads,
        sum(mqls) as mqls,
        sum(sqls) as sqls,

        sum(opportunities) as opportunities,
        sum(closed_won) as closed_won,
        sum(closed_lost) as closed_lost,
        sum(open_opportunities) as open_opportunities,

        sum(crm_won_revenue_eur) as crm_won_revenue_eur,
        sum(crm_booked_gross_profit_eur) as crm_booked_gross_profit_eur,
        sum(weighted_pipeline_eur) as weighted_pipeline_eur

    from {{ ref('fct_campaign_performance') }}
    group by channel

)

select
    *,

    ecommerce_revenue_eur + crm_won_revenue_eur
        as combined_marketing_associated_revenue_eur,

    ecommerce_contribution_eur + crm_booked_gross_profit_eur
        as indicative_combined_contribution_eur,

    safe_divide(
        ecommerce_revenue_eur,
        marketing_spend_eur
    ) as ecommerce_roas,

    safe_divide(
        marketing_spend_eur,
        ecommerce_purchases
    ) as ecommerce_cost_per_purchase_eur,

    safe_divide(
        ecommerce_contribution_eur,
        ecommerce_revenue_eur
    ) as ecommerce_contribution_margin,

    safe_divide(
        mqls,
        crm_leads
    ) as crm_mql_rate,

    safe_divide(
        sqls,
        crm_leads
    ) as crm_sql_rate,

    safe_divide(
        closed_won,
        closed_won + closed_lost
    ) as closed_opportunity_win_rate

from channel_totals
