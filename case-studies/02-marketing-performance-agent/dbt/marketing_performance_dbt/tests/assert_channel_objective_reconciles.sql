with campaign_totals as (

    select
        channel,
        objective,
        count(*) as campaigns,
        sum(marketing_spend_eur) as spend,
        sum(ecommerce_revenue_eur) as ecommerce_revenue,
        sum(crm_won_revenue_eur) as crm_revenue,
        sum(indicative_combined_contribution_eur) as contribution,
        sum(crm_leads) as crm_leads,
        sum(mqls) as mqls,
        sum(sqls) as sqls,
        sum(opportunities) as opportunities,
        sum(closed_won) as closed_won
    from {{ ref('fct_campaign_performance') }}
    group by channel, objective

),

objective_totals as (

    select
        channel,
        objective,
        count(*) as row_count,
        sum(campaigns) as campaigns,
        sum(marketing_spend_eur) as spend,
        sum(ecommerce_revenue_eur) as ecommerce_revenue,
        sum(crm_won_revenue_eur) as crm_revenue,
        sum(combined_marketing_associated_revenue_eur) as combined_revenue,
        sum(indicative_combined_contribution_eur) as contribution,
        sum(crm_leads) as crm_leads,
        sum(mqls) as mqls,
        sum(sqls) as sqls,
        sum(opportunities) as opportunities,
        sum(closed_won) as closed_won
    from {{ ref('fct_channel_objective_performance') }}
    group by channel, objective

)

select
    coalesce(c.channel, o.channel) as channel,
    coalesce(c.objective, o.objective) as objective

from campaign_totals c
full outer join objective_totals o
    on c.channel = o.channel
    and c.objective = o.objective

where
    c.channel is null
    or o.channel is null
    or o.row_count != 1
    or o.campaigns is distinct from c.campaigns
    or o.spend is distinct from c.spend
    or o.ecommerce_revenue is distinct from c.ecommerce_revenue
    or o.crm_revenue is distinct from c.crm_revenue
    or o.combined_revenue is distinct from
        (c.ecommerce_revenue + c.crm_revenue)
    or o.contribution is distinct from c.contribution
    or o.crm_leads is distinct from c.crm_leads
    or o.mqls is distinct from c.mqls
    or o.sqls is distinct from c.sqls
    or o.opportunities is distinct from c.opportunities
    or o.closed_won is distinct from c.closed_won
