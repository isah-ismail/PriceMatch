"""Read-only database objects owned by the database team (``database/handover``).

``v_canonical_products`` is the catalog: products that were not superseded by a
cross-retailer match. ``product_canonical_map`` resolves a superseded product id
to its canonical id. ``v_combined_latest_prices`` is one row per listing with
the retailer, the specifications and the most recent recorded price;
``v_combined_price_history`` is one row per listing per observation date. Both
merge the shared inflation prices with separately imported prices, so the API
never reads ``raw_prices``.
"""

from sqlalchemy import JSON, BigInteger, Boolean, Column, Date, DateTime, MetaData, Numeric, String, Table, Text

views = MetaData()

canonical_products = Table(
    "v_canonical_products",
    views,
    Column("id", BigInteger),
    Column("name", Text),
    Column("brand", Text),
    Column("model", Text),
    Column("variant", Text),
    Column("barcode", Text),
    Column("image_url", Text),
    Column("category_id", BigInteger),
)

product_canonical_map = Table(
    "product_canonical_map",
    views,
    Column("product_id", BigInteger),
    Column("canonical_product_id", BigInteger),
)

latest_prices = Table(
    "v_combined_latest_prices",
    views,
    Column("listing_id", BigInteger),
    Column("product_id", BigInteger),
    Column("listing_key", Text),
    Column("retailer_product_id", Text),
    Column("source_id", Text),
    Column("retailer_id", Text),
    Column("retailer_name", Text),
    Column("retailer_website", Text),
    Column("title", Text),
    Column("product_url", Text),
    Column("image_url", Text),
    Column("item_condition", Text),
    Column("currency", String(3)),
    Column("in_stock", Boolean),
    Column("availability_checked_at", DateTime(timezone=True)),
    Column("last_seen_at", DateTime(timezone=True)),
    Column("brand", Text),
    Column("model_code", Text),
    Column("family", Text),
    Column("color", Text),
    Column("storage_gb", Numeric),
    Column("ram_gb", Numeric),
    Column("screen_size_in", Numeric),
    Column("capacity", Text),
    Column("processor", Text),
    Column("connectivity", Text),
    Column("is_bundle", Boolean),
    Column("quality_status", Text),
    Column("attributes", JSON),
    Column("latest_price", Numeric(12, 2)),
    Column("price_date", Date),
    Column("price_source", Text),
)

price_history = Table(
    "v_combined_price_history",
    views,
    Column("listing_id", BigInteger),
    Column("product_id", BigInteger),
    Column("price_date", Date),
    Column("price", Numeric(12, 2)),
    Column("currency", String(3)),
    Column("price_source", Text),
)
