
"""Build reproducible Olist acquisition analytics tables."""

from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
PROCESSED.mkdir(parents=True, exist_ok=True)

database_path = PROCESSED / "olist_analytics.duckdb"
con = duckdb.connect(str(database_path))

files = {
    "leads": RAW / "Marketing_Funnel_Olist"
             / "olist_marketing_qualified_leads_dataset.csv",
    "deals": RAW / "Marketing_Funnel_Olist"
             / "olist_closed_deals_dataset.csv",
    "sellers": RAW / "Ecommerce_PublicDataset_Olist"
               / "olist_sellers_dataset.csv",
    "items": RAW / "Ecommerce_PublicDataset_Olist"
             / "olist_order_items_dataset.csv",
    "orders": RAW / "Ecommerce_PublicDataset_Olist"
              / "olist_orders_dataset.csv",
}

for table, path in files.items():
    if not path.is_file():
        raise FileNotFoundError(path)

    safe_path = path.as_posix().replace("'", "''")
    con.execute(
        f"CREATE OR REPLACE TEMP VIEW {table} AS "
        f"SELECT * FROM read_csv_auto('{safe_path}')"
    )

# One row per marketing-qualified lead.
# Sales are based on delivered order items purchased after the won date.
con.execute("""
CREATE OR REPLACE TABLE seller_outcomes AS
SELECT
    l.mql_id,
    COALESCE(NULLIF(TRIM(l.origin), ''), 'unknown') AS origin,
    l.first_contact_date,
    d.seller_id,
    d.won_date,

    d.mql_id IS NOT NULL AS deal_won,
    s.seller_id IS NOT NULL AS linked_ecommerce_seller,

    COUNT(DISTINCT CASE
        WHEN o.order_status = 'delivered'
         AND TRY_CAST(o.order_purchase_timestamp AS TIMESTAMP)
             >= TRY_CAST(d.won_date AS TIMESTAMP)
        THEN o.order_id
    END) AS delivered_orders_after_win,

    COALESCE(SUM(CASE
        WHEN o.order_status = 'delivered'
         AND TRY_CAST(o.order_purchase_timestamp AS TIMESTAMP)
             >= TRY_CAST(d.won_date AS TIMESTAMP)
        THEN COALESCE(TRY_CAST(i.price AS DECIMAL(18,2)), 0)
        ELSE 0
    END), 0) AS delivered_item_value_after_win_brl

FROM leads l
LEFT JOIN deals d
    ON l.mql_id = d.mql_id
LEFT JOIN sellers s
    ON d.seller_id = s.seller_id
LEFT JOIN items i
    ON s.seller_id = i.seller_id
LEFT JOIN orders o
    ON i.order_id = o.order_id

GROUP BY
    l.mql_id,
    l.origin,
    l.first_contact_date,
    d.mql_id,
    d.seller_id,
    d.won_date,
    s.seller_id
""")

# Aggregate the full marketing funnel by acquisition source.
con.execute("""
CREATE OR REPLACE TABLE acquisition_by_source AS
SELECT
    origin,
    COUNT(*) AS qualified_leads,

    COUNT(*) FILTER (
        WHERE deal_won
    ) AS closed_deals,

    COUNT(*) FILTER (
        WHERE linked_ecommerce_seller
    ) AS linked_sellers,

    COUNT(*) FILTER (
        WHERE delivered_orders_after_win > 0
    ) AS sellers_with_post_win_orders,

    SUM(delivered_orders_after_win)
        AS delivered_seller_orders_after_win,

    ROUND(
        SUM(delivered_item_value_after_win_brl), 2
    ) AS delivered_item_value_after_win_brl

FROM seller_outcomes
GROUP BY origin
""")

# Basic reconciliation checks.
totals = con.execute("""
SELECT
    COUNT(*),
    COUNT(*) FILTER (WHERE deal_won),
    COUNT(*) FILTER (WHERE linked_ecommerce_seller)
FROM seller_outcomes
""").fetchone()

assert totals == (8000, 842, 380), (
    f"Unexpected reconciliation totals: {totals}"
)

print("\n=== MODEL VALIDATION ===")
print(f"Qualified leads: {totals[0]:,}")
print(f"Closed deals: {totals[1]:,}")
print(f"Linked ecommerce sellers: {totals[2]:,}")

print("\n=== ACQUISITION SOURCE PERFORMANCE ===")

results = con.execute("""
SELECT
    origin,
    qualified_leads,
    closed_deals,
    linked_sellers,
    sellers_with_post_win_orders,
    delivered_item_value_after_win_brl
FROM acquisition_by_source
ORDER BY closed_deals DESC
""").fetchall()

for row in results:
    print(row)

con.close()

print(f"\nDatabase created: {database_path}")
