select
    campaign_id
from {{ ref('fct_campaign_performance') }}
where
    abs(
        combined_marketing_associated_revenue_eur
        - (ecommerce_revenue_eur + crm_won_revenue_eur)
    ) > 0.01

    or abs(
        indicative_combined_contribution_eur
        - (ecommerce_contribution_eur + crm_booked_gross_profit_eur)
    ) > 0.01
