select
    campaign_id,
    date,
    count(*) as row_count
from {{ ref('stg_campaign_daily') }}
group by campaign_id, date
having count(*) > 1
