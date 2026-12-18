"""Read-only database objects owned by the database team (``database/handover``).

``v_canonical_products`` is the catalog: products that were not superseded by a
cross-retailer match. ``product_canonical_map`` resolves a superseded product id
to its canonical id. ``mv_combined_latest_prices`` is one row per listing with
the retailer, the specifications and the most recent recorded price (a
materialized copy of ``v_combined_latest_prices``, refreshed after the daily
load); ``v_combined_price_history`` is one row per listing per observation
date. Both merge the shared inflation prices with separately imported prices,
so the API never reads ``raw_prices``. ``mv_catalog_browse`` is one row per
canonical product with its offer counts and cheapest listing (migration 020),
indexed for the product list; it is refreshed with ``mv_combined_latest_prices``.

Financial services (annual card fees) have their own ids and views:
``v_financial_latest_fees`` (one row per service with its latest fee
observation), ``v_financial_fee_history`` and ``v_financial_comparisons``
(comparison candidates between two services, not verified equivalents).

The shared inflation catalog (about 500k raw records) is browsed through
``v_inflation_classified_catalog`` and ``v_inflation_price_history``, keyed by
``raw_product_id``; those ids are never accepted by favorites or alerts.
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
    Column("original_product_id", BigInteger),
    Column("canonical_product_id", BigInteger),
)

latest_prices = Table(
    "mv_combined_latest_prices",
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

catalog_browse = Table(
    "mv_catalog_browse",
    views,
    Column("product_id", BigInteger),
    Column("name", Text),
    Column("brand", Text),
    Column("model", Text),
    Column("category_id", BigInteger),
    Column("category_code", String(2)),
    Column("image_url", Text),
    Column("offer_count", BigInteger),
    Column("retailer_count", BigInteger),
    Column("in_stock_count", BigInteger),
    Column("lowest_listing_id", BigInteger),
    Column("latest_price", Numeric(12, 2)),
    Column("price_date", Date),
    Column("in_stock", Boolean),
    Column("currency", String(3)),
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

financial_latest_fees = Table(
    "v_financial_latest_fees",
    views,
    Column("service_id", BigInteger),
    Column("retailer_id", Text),
    Column("provider_name", Text),
    Column("original_name", Text),
    Column("service_name", Text),
    Column("card_name", Text),
    Column("service_type", Text),
    Column("service_variant", Text),
    Column("fee_type", Text),
    Column("card_role", Text),
    Column("fee_period", Text),
    Column("category_id", BigInteger),
    Column("quality_status", Text),
    Column("review_reason", Text),
    Column("application_status", Text),
    Column("product_url", Text),
    Column("observation_id", BigInteger),
    Column("observation_date", Date),
    Column("fee_amount", Numeric(12, 2)),
    Column("currency", Text),
    Column("currency_source", Text),
    Column("is_zero_fee", Boolean),
)

financial_fee_history = Table(
    "v_financial_fee_history",
    views,
    Column("observation_id", BigInteger),
    Column("service_id", BigInteger),
    Column("observation_date", Date),
    Column("fee_amount", Numeric(12, 2)),
    Column("currency", Text),
    Column("currency_source", Text),
    Column("is_zero_fee", Boolean),
)

financial_comparisons = Table(
    "v_financial_comparisons",
    views,
    Column("comparison_id", BigInteger),
    Column("service_a_id", BigInteger),
    Column("service_b_id", BigInteger),
    Column("provider_a", Text),
    Column("provider_b", Text),
    Column("service_a", Text),
    Column("service_b", Text),
    Column("latest_fee_a", Numeric(12, 2)),
    Column("latest_fee_b", Numeric(12, 2)),
    Column("currency_a", Text),
    Column("currency_b", Text),
    Column("observation_date_a", Date),
    Column("observation_date_b", Date),
    Column("card_role_a", Text),
    Column("card_role_b", Text),
    Column("fee_period_a", Text),
    Column("fee_period_b", Text),
    Column("quality_a", Text),
    Column("quality_b", Text),
    Column("normalized_similarity_score", Numeric(6, 4)),
    Column("decision", Text),
    Column("passes_basic_fee_checks", Boolean),
)

inflation_catalog = Table(
    "v_inflation_classified_catalog",
    views,
    Column("raw_product_id", BigInteger),
    Column("raw_category", String(2)),
    Column("source_id", Text),
    Column("retailer_id", Text),
    Column("retailer_name", Text),
    Column("product_name", Text),
    Column("product_key", Text),
    Column("variant_key", Text),
    Column("brand", Text),
    Column("pack_qty", Numeric),
    Column("pack_unit", Text),
    Column("coicop_code", Text),
    Column("first_seen", Date),
    Column("last_seen", Date),
    Column("listing_id", BigInteger),
    Column("product_id", BigInteger),
    Column("integration_status", Text),
    Column("category_id", BigInteger),
    Column("category_name", Text),
    Column("category_slug", Text),
    Column("classification_status", Text),
)

inflation_price_history = Table(
    "v_inflation_price_history",
    views,
    Column("raw_product_id", BigInteger),
    Column("raw_category", String(2)),
    Column("price_date", Date),
    Column("price", Numeric(12, 2)),
)


retailer_branding = Table(
    "retailer_branding",
    views,
    Column("retailer_id", Text),
    Column("logo_url", Text),
)
