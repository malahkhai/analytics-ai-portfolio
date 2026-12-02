
SELECT
    origin AS acquisition_source,
    qualified_leads,
    closed_deals,

    ROUND(
        100.0 * closed_deals
        / NULLIF(qualified_leads, 0),
        2
    ) AS lead_to_win_rate_pct,

    linked_sellers,
    sellers_with_post_win_orders,

    delivered_item_value_after_win_brl

FROM acquisition_by_source

ORDER BY closed_deals DESC;
