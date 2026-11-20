{{ config(materialized='view') }}

with objective_totals as (

    select
        channel,
        objective,
        count(*) as campaigns,

        sum(marketing_spend_eur) as marketing_spend_eur,
        sum(impressions) as impressions,
        sum(clicks) as clicks,
        sum(sessions) as sessions,

        sum(marketing_leads) as marketing_leads,
        sum(ecommerce_purchases) as ecommerce_purchases,

        sum(ecommerce_revenue_eur) as ecommerce_revenue_eur,
        sum(ecommerce_contribution_eur) as ecommerce_contribution_eur,

        sum(crm_leads) as crm_leads,
        sum(mqls) as mqls,
        sum(sqls) as sqls,
        sum(opportunities) as opportunities,
        sum(closed_won) as closed_won,
        sum(closed_lost) as closed_lost,

        sum(crm_won_revenue_eur) as crm_won_revenue_eur,
        sum(crm_booked_gross_profit_eur) as crm_booked_gross_profit_eur,
        sum(weighted_pipeline_eur) as weighted_pipeline_eur,

        sum(combined_marketing_associated_revenue_eur)
            as combined_marketing_associated_revenue_eur,

        sum(indicative_combined_contribution_eur)
            as indicative_combined_contribution_eur

    from {{ ref('fct_campaign_performance') }}

    group by channel, objective

)

select
    *,

    safe_divide(clicks, impressions) as ctr,

    safe_divide(
        marketing_spend_eur * 1000,
        impressions
    ) as cpm_eur,

    safe_divide(
        marketing_spend_eur,
        clicks
    ) as cpc_eur,

    safe_divide(
        marketing_spend_eur,
        marketing_leads
    ) as cost_per_marketing_lead_eur,

    safe_divide(
        marketing_spend_eur,
        mqls
    ) as cost_per_mql_eur,

    safe_divide(
        marketing_spend_eur,
        sqls
    ) as cost_per_sql_eur,

    safe_divide(
        marketing_spend_eur,
        opportunities
    ) as cost_per_opportunity_eur,

    safe_divide(
        marketing_spend_eur,
        ecommerce_purchases
    ) as ecommerce_cost_per_purchase_eur,

    safe_divide(
        ecommerce_revenue_eur,
        marketing_spend_eur
    ) as ecommerce_roas,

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

from objective_totals
