select
    campaign_id,
    date,
    gross_profit_eur,
    actual_spend_eur,
    variable_platform_fee_eur,
    contribution_after_media_eur
from {{ ref('stg_campaign_daily') }}
where
    gross_profit_eur is null
    or actual_spend_eur is null
    or variable_platform_fee_eur is null
    or contribution_after_media_eur is null
    or abs(
        contribution_after_media_eur
        - (gross_profit_eur - actual_spend_eur - variable_platform_fee_eur)
    ) > 0.02
