with daily as (
    select
        campaign_id,
        sum(actual_spend_eur) as spend,
        sum(attributed_revenue_eur) as revenue,
        sum(contribution_after_media_eur) as contribution,
        sum(crm_captured_leads) as captured
    from {{ ref('stg_campaign_daily') }}
    group by campaign_id
),

leads as (
    select
        campaign_id,
        count(*) as lead_count,
        countif(mql_date is not null) as mql_count,
        countif(sql_date is not null) as sql_count
    from {{ ref('stg_crm_leads') }}
    group by campaign_id
),

opps as (
    select
        campaign_id,
        count(*) as opportunity_count,
        countif(stage = 'Closed Won') as won_count,
        sum(closed_won_revenue_eur) as won_revenue
    from {{ ref('stg_crm_opportunities') }}
    group by campaign_id
)

select
    c.campaign_id
from {{ ref('stg_campaigns') }} c
left join {{ ref('fct_campaign_performance') }} m
    on c.campaign_id = m.campaign_id
left join daily d
    on c.campaign_id = d.campaign_id
left join leads l
    on c.campaign_id = l.campaign_id
left join opps o
    on c.campaign_id = o.campaign_id
where
    m.campaign_id is null
    or m.marketing_spend_eur != coalesce(d.spend, 0)
    or m.ecommerce_revenue_eur != coalesce(d.revenue, 0)
    or m.ecommerce_contribution_eur != coalesce(d.contribution, 0)
    or m.crm_captured_leads != coalesce(d.captured, 0)
    or m.crm_leads != coalesce(l.lead_count, 0)
    or m.mqls != coalesce(l.mql_count, 0)
    or m.sqls != coalesce(l.sql_count, 0)
    or m.opportunities != coalesce(o.opportunity_count, 0)
    or m.closed_won != coalesce(o.won_count, 0)
    or m.crm_won_revenue_eur != coalesce(o.won_revenue, 0)
