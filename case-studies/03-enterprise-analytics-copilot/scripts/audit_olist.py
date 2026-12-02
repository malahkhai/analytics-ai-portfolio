
"""Audit Olist datasets and key relationships before SQL modeling."""

from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

files = {
    "leads": RAW / "Marketing_Funnel_Olist"
             / "olist_marketing_qualified_leads_dataset.csv",
    "deals": RAW / "Marketing_Funnel_Olist"
             / "olist_closed_deals_dataset.csv",
    "sellers": RAW / "Ecommerce_PublicDataset_Olist"
               / "olist_sellers_dataset.csv",
    "orders": RAW / "Ecommerce_PublicDataset_Olist"
              / "olist_orders_dataset.csv",
    "order_items": RAW / "Ecommerce_PublicDataset_Olist"
                   / "olist_order_items_dataset.csv",
}

con = duckdb.connect()

print("\n=== DATASET ROW COUNTS ===")

for table, path in files.items():
    if not path.is_file():
        raise FileNotFoundError(path)

    safe_path = path.as_posix().replace("'", "''")

    con.execute(
        f"CREATE VIEW {table} AS "
        f"SELECT * FROM read_csv_auto('{safe_path}')"
    )

    count = con.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]

    print(f"{table}: {count:,} rows")

checks = {
    "Duplicate lead MQL IDs": """
        SELECT COUNT(*) - COUNT(DISTINCT mql_id)
        FROM leads
    """,
    "Duplicate closed-deal MQL IDs": """
        SELECT COUNT(*) - COUNT(DISTINCT mql_id)
        FROM deals
    """,
    "Repeated seller IDs in closed deals": """
        SELECT COUNT(seller_id) - COUNT(DISTINCT seller_id)
        FROM deals
    """,
    "Closed deals matching marketing leads": """
        SELECT COUNT(*)
        FROM deals d
        WHERE EXISTS (
            SELECT 1 FROM leads l WHERE l.mql_id = d.mql_id
        )
    """,
    "Closed deals matching ecommerce sellers": """
        SELECT COUNT(*)
        FROM deals d
        WHERE EXISTS (
            SELECT 1 FROM sellers s WHERE s.seller_id = d.seller_id
        )
    """,
    "Acquired sellers with delivered orders": """
        SELECT COUNT(DISTINCT d.seller_id)
        FROM deals d
        JOIN order_items i ON d.seller_id = i.seller_id
        JOIN orders o ON i.order_id = o.order_id
        WHERE o.order_status = 'delivered'
    """,
}

print("\n=== DATA QUALITY AND RELATIONSHIPS ===")

for label, query in checks.items():
    value = con.execute(query).fetchone()[0]
    print(f"{label}: {value:,}")

print("\n=== LEAD ACQUISITION SOURCES ===")

rows = con.execute("""
    SELECT
        COALESCE(origin, 'Unknown') AS source,
        COUNT(*) AS leads
    FROM leads
    GROUP BY 1
    ORDER BY leads DESC
    LIMIT 10
""").fetchall()

for source, count in rows:
    print(f"{source}: {count:,}")

con.close()
