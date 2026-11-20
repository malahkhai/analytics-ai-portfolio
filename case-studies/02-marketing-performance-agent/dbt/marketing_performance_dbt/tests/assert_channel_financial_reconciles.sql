with campaign_totals as (

    select
        channel,
        sum(marketing_spend_eur) as spend_eur,
        sum(ecommerce_revenue_eur) as ecommerce_revenue_eur,
        sum(crm_won_revenue_eur) as crm_revenue_eur,
        sum(ecommerce_contribution_eur) as ecommerce_contribution_eur,
        sum(crm_booked_gross_profit_eur) as crm_gross_profit_eur

    from {{ ref('fct_campaign_performance') }}
    group by channel

)

select
    coalesce(ch.channel, c.channel) as channel

from {{ ref('fct_channel_performance') }} ch

full outer join campaign_totals c
    on ch.channel = c.channel

where
    ch.channel is null
    or c.channel is null

    or abs(ch.marketing_spend_eur - c.spend_eur) > 0.01

    or abs(
        ch.combined_marketing_associated_revenue_eur
        - (c.ecommerce_revenue_eur + c.crm_revenue_eur)
    ) > 0.01

    or abs(
        ch.indicative_combined_contribution_eur
        - (c.ecommerce_contribution_eur + c.crm_gross_profit_eur)
    ) > 0.01
