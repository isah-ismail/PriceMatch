# PriceMatch Database — Backend Integration

## 1. Current environment

- Database server: 195
- PostgreSQL version: 16
- Database: enf
- Application schema: pricematch
- Schema snapshot: November 29, 2026
- Server-based schema extensions: 003-018
- Original standalone migrations 000-002: deprecated

The live database currently contains:

- 35,343 product records
- 35,349 retailer listings
- 35,349 listing specification records
- 18,684 inflation-linked listings
- 12,557 separately imported price observations
- 850 reference comparison pairs
- 766 matching predictions
- 155 pending matching reviews

Product records are not necessarily unique canonical products.
Audited smartphone grouping is deployed; broader exact-product matching remains ongoing.

## 2. Schema reference files

- pricematch_schema.sql: live schema-only export
- schema_columns.csv: column names, types and nullability
- view_definitions.csv: SQL definitions of database views

These files document the live database.
Do not execute the schema export on server 195.

## 3. Backend model mapping

Products:
  pricematch.products
  Primary key: id (bigint)

Retailer offers:
  pricematch.listings
  Primary key: id (bigint)
  Product reference: product_id
  Listing identity: source_id + listing_key

Specifications:
  pricematch.listing_specs
  Primary key: listing_id

Categories:
  pricematch.categories
  Primary key: id
  Hierarchy: parent_id

Retailer identifiers are text, not integers.
Brands are text attributes, not separate brand IDs.

Existing API response field names may be preserved
through explicit database-to-response mappings.

## 4. Recommended read interfaces

pricematch.v_listings
  Listing details, retailer information and specifications.

pricematch.v_combined_latest_prices
  Latest recorded price for each listing.

pricematch.v_combined_price_history
  Historical prices from both shared inflation data
  and separately imported price observations.

pricematch.v_category_descendants
  Ancestor and descendant category relationships.

Use the combined price views instead of querying
public.raw_prices directly.

## 5. Example queries

Product search:

SELECT id, name, brand, category_id
FROM pricematch.v_canonical_products
WHERE name ILIKE '%iphone%'
ORDER BY id
LIMIT 20;

Offers for a product (example ID):

SELECT listing_id, product_id, retailer_id,
       retailer_name, title, latest_price,
       currency, price_date, price_age_days,
       price_source, in_stock
FROM pricematch.v_combined_latest_prices
WHERE product_id = 37045
ORDER BY latest_price ASC NULLS LAST;

Price history (example listing ID):

SELECT listing_id, price_date, price,
       currency, price_source
FROM pricematch.v_combined_price_history
WHERE listing_id = 37051
ORDER BY price_date;

Category descendants (example category ID):

SELECT descendant_id
FROM pricematch.v_category_descendants
WHERE ancestor_id = 1;

Replace example IDs with actual API parameters.
Use parameterized SQL in application code.

## 6. Nullability and price semantics

- Missing prices must remain null, not zero.
- Missing categories and brands must not prevent search.
- Stock availability supports true, false and null.
- A recorded price does not establish stock availability.
- Price dates represent observation dates.
- Product URLs and image URLs may be unavailable.
- Do not describe historical observations as live prices.
- Do not compare prices across different currencies.
- Retailer filters must restrict both prices and offer counts.

## 7. Favorites

Table: pricematch.favorites

Columns:
- user_id: UUID
- product_id: bigint
- created_at: timestamptz

Primary key: (user_id, product_id)

user_id references public.users.id.
product_id references pricematch.products.id.

Anonymous browser-generated user keys cannot be
inserted directly into this structure.

Authentication and user identity must be coordinated.

## 8. Price alerts

Table: pricematch.price_alerts

Columns:
- id: bigint
- user_id: UUID
- product_id: bigint
- listing_id: nullable bigint
- target_price: numeric(12,2), greater than zero
- currency: char(3), default TRY
- is_active: boolean
- created_at: timestamptz
- last_triggered_at: nullable timestamptz

A non-null listing_id must belong to the specified product.

Alert events:
  pricematch.alert_events

Columns:
- id
- alert_id
- observed_price
- price_date
- triggered_at
- delivery_status
- delivered_at

Delivery statuses: pending, sent, failed.

Duplicate events are prevented per alert and price date.

All user-specific operations must enforce ownership.
Automatic notification delivery is not yet implemented.

Do not create replacement favorites or alert tables.

## 9. Product matching

Matching evidence is stored in:

- comparison_pairs
- matching_runs
- matching_predictions
- match_reviews

Benchmark predictions are not automatically approved
canonical product matches.

Do not independently merge product identities.
Audited canonical smartphone integration is deployed. Additional matching reviews remain pending.

## 10. Shared database dependencies

The PriceMatch schema depends on shared objects:

- public.raw_products
- public.raw_prices
- public.sources
- public.retailers
- public.coicop
- public.users

Do not modify these shared objects.

The schema export is not a standalone installer.
Distributed category connectivity is operational across all four servers.

## 11. Migration and importer safety

Migrations 003-018 have been applied on the live server.

Migration tracking reconciliation and fresh installation
testing remain pending.

Do not run the migration runner against server 195
until the database team approves it.

Import scripts are retained for reproducibility.
They are not intended to be executed by the backend.

## 12. Backend implementation priorities

Ready for integration:
- Product search and pagination
- Category hierarchy and filtering
- Retailer filtering
- Listing specifications
- Latest recorded prices
- Historical price retrieval
- Three-state stock availability

Requires further coordination:
- Authentication
- Favorites and alert persistence
- Canonical cross-retailer product grouping
- Financial service comparisons
- Distributed API performance optimization
- Live database access and integration testing

Database credentials must never be committed to GitHub.

## 13. Importer environment

The import scripts currently assume:

- Repository location: ~/PriceMatch
- PostgreSQL database: enf
- Python dependency: psycopg2
- Original team datasets in their expected directories

These are controlled initial-import scripts, not
automated incremental synchronization jobs.

Do not rerun them against populated tables.
The database team manages their execution.

The live database migration tracking history
has not yet been reconciled with the repository.

## Canonical product integration - 2026-11-28

The live database now includes:

- pricematch.product_canonical_map
- pricematch.canonical_listing_audit
- pricematch.v_canonical_products

Catalog endpoints should query v_canonical_products instead
of the unfiltered products table.

Resolve historical product IDs before product-detail,
favorites and price-alert operations:

SELECT COALESCE(
    (
        SELECT canonical_product_id
        FROM pricematch.product_canonical_map
        WHERE original_product_id = :product_id
    ),
    :product_id
) AS resolved_product_id;

Here :product_id represents a bound application parameter.

The latest-price and history views already reflect the
updated listing-to-product relationships.

Backend requirements:

- Handle NULL latest_price values.
- Exclude missing prices from minimum-price calculations.
- Distinguish listing count from distinct retailer count.
- Preserve multiple legitimate offers from one retailer.
- Display price observation dates and price sources.
- Do not treat unknown stock status as confirmed availability.
- Resolve superseded proposed_product_id values when displaying
  historical matching reviews.

Current verified totals:

- Stored products: 35,343
- Visible products: 35,287
- Listings: 35,349
- Canonical groups: 49
- Canonical mappings: 56
- Matching reviews: 155
- Matching predictions: 766

## Financial services integration (Migration 014)

Financial services are now available through dedicated views:

- pricematch.v_financial_services
- pricematch.v_financial_fee_history
- pricematch.v_financial_latest_fees
- pricematch.v_financial_comparisons

The financial_comparison_links table provides indexed
relationships between imported service comparison records
and financial catalog identities.

Financial service IDs are catalog staging IDs, not physical
product IDs. Do not use them interchangeably.

Financial service browsing should preserve provider,
card role, fee period, currency, quality status and
observation date.

Zero fees are valid. Unknown currency is nullable.

The comparison view contains candidate and rejected
comparisons. The decision field and passes_basic_fee_checks
must be respected.

There are currently 182 comparable-service candidates,
but none pass every basic fee comparison check.

Financial services are not currently supported by the
physical-product favorites and price-alert foreign keys.

See database/financial_integration/README.md for details.

## Expanded inflation catalog - Migration 015

The shared inflation catalog is accessible through PriceMatch
views without copying raw records or historical observations.

### Catalog interfaces

Use pricematch.v_inflation_catalog for source-backed discovery.

Use pricematch.v_inflation_unlinked_catalog when presenting
raw-only records alongside the existing core catalog.

This avoids duplicating records already linked to core listings,
but does not guarantee elimination of all semantic duplicates.

### Latest recorded price

SELECT *
FROM pricematch.get_inflation_latest_price(
    10000000001, '01'
);

### Historical prices

SELECT price_date, price
FROM pricematch.v_inflation_price_history
WHERE raw_product_id = 10000000001
  AND raw_category = '01'
  AND price_date >= CURRENT_DATE - 30
  AND price_date <= CURRENT_DATE
ORDER BY price_date DESC;

### API integration recommendations

Suggested separate routes:

GET /inflation/catalog
GET /inflation/catalog/{raw_product_id}
GET /inflation/catalog/{raw_product_id}/history

Resolve the category from the catalog before price retrieval.

Use parameterized SQL, bounded page sizes, cursor pagination
and query timeouts.

Use raw_product_id as the source-backed identity.
Do not pass raw IDs to existing core favorites or alerts.

Price observations are historical records, not live offers.
Currency and pricing units require source-level validation.

Generic inflation catalog matches must remain separate
from verified PriceMatch canonical product matches.

Distributed category coverage is operational through the shared public.all_* views on server 195.

## Inflation classification - Migration 016

Use pricematch.v_inflation_classified_catalog for
category-aware inflation catalog discovery.

Additional fields:

- category_id
- category_name
- category_slug
- matched_prefix
- classification_status

Classification status values:

- coicop_mapped
- missing_coicop
- unmapped_coicop

Category IDs may be NULL.

For category browsing, filter category_id using the
existing category hierarchy and descendant relationships.

Use integration_status = 'raw_only' when combining
inflation discovery with the core catalog.

Do not interpret raw_category as the final product category.

## Historical database readiness snapshot - 2026-11-28

- 20 tables
- 18 views
- 126 validated constraints
- 63 valid indexes
- 35,343 stored products
- 35,287 visible canonical products
- 35,349 listings and specifications
- 498,982 accessible inflation records
- 319,247 classified inflation records
- 477 financial services
- 52,232 financial comparison records
- 766 matching predictions
- 155 pending match reviews
- 56 canonical product mappings
- 105 audited canonical listing assignments

Integrity checks found no missing listing specifications,
invalid indexes, unvalidated constraints or listings
assigned to superseded products.

## Outstanding integration dependencies

- Distributed category connectivity completed on November 29.
- Backend integration partially verified; bulk query optimization and dedicated login testing remain pending.
- Frontend and API end-to-end testing.
- Authentication compatibility for favorites and alerts.
- Source-level currency and pricing-unit validation.
- Additional exact-product matching and review resolution.
- Backup restoration testing.

Do not run legacy standalone migrations against enf.
The deployed pricematch schema is authoritative.

## Distributed integration - Migration 017

Deployed November 29, 2026.

The inflation catalog and price history now cover all
13 categories across servers 195, 119, 201 and 88.

Verified catalog snapshot:
- 1,644,694 raw product records
- 18,684 core-linked records
- 1,626,010 raw-only records

Additional shared dependencies:
- public.all_raw_products
- public.all_raw_prices
- public.all_sources
- public.all_product_matches

These shared views and their FDW infrastructure must
exist before applying Migration 017.

Do not recreate or modify the shared public objects
from the PriceMatch backend.

The schema export is not a standalone database installer.

For individual inflation latest-price retrieval, use:

SELECT *
FROM pricematch.get_inflation_latest_price(
    20000000001, '02'
);

Filter by both raw product ID and raw category.
Retrieve prices for bounded catalog pages rather than
aggregating the entire distributed price history.

## Latest-price optimization - Migration 018

Deployed November 29, 2026.

The combined latest-price view now retrieves the latest
shared observation and latest recorded sample separately.

The newer observation wins. Shared observations retain
priority when dates are identical.

The existing view interface is preserved.

Validation across 102 listings returned zero mismatches.

## Backend performance recommendations

- Paginate products before retrieving associated offers
  whenever compatible with the requested filtering and sorting.
- Avoid computing latest prices for every catalog record
  when only a small page is requested.
- Avoid unnecessary price-history joins for retailer metadata.
- Use bounded historical price queries.
- Preserve currency, observation date and price source.
- Use the dedicated backend role rather than personal credentials.

All 46 automated backend tests passed.

Live product detail, offers and history requests completed
in under one second after Migration 018.

Bulk product retrieval and retailer queries returned HTTP 200
but remain too slow for production use.

Inflation catalog endpoint optimization remains outstanding.

## Database access

The pricematch_backend role has initial catalog read grants,
including canonical products, canonical ID mapping,
combined prices, categories, financial interfaces and
inflation catalog interfaces.

Direct authentication as this role remains unverified.

User-specific write permissions must be coordinated with
authentication and authorization implementation.

Do not expose unauthenticated favorites or alert operations.

## Ingestion scheduling

Server 119 automatic ingestion is enabled and active.

Scheduled times: 23:30 UTC and 06:30 UTC.

First automatic execution and PostgreSQL restart recovery
remain to be verified.

See DATABASE_STATUS.md for the latest deployment status,
verified metrics, performance results and limitations.

## Materialized latest prices - Migration 019

Deployed November 30, 2026.

Backend read interface:
pricematch.mv_combined_latest_prices

The original latest-price view remains available.

Verified results:
- 35,349 unique listings
- 31,241 listings with recorded prices
- Four indexes
- Total storage: 29 MB
- Zero mismatches across 100 sampled listings
- Full listing count: 34.466 ms
- Product aggregation sample: 28.048 ms
- Individual product offers: 2.242 ms
- Concurrent refresh: 58.068 seconds

Concurrent refresh is supported through the unique
listing_id index.

Refresh script:
database/scripts/refresh_latest_prices.sh

The script prevents overlapping refresh executions.

Automatic post-ingestion refresh coordination is pending.
Materialized prices and calculated price ages reflect
the most recent successful refresh.

Both scheduled ingestion executions on server 119
completed successfully on November 30.

Backend end-to-end performance and dedicated account
authentication remain to be verified.

## Secure refresh and backend permissions

Migrations 020 and 021 are deployed.

Refresh function:
SELECT pricematch.refresh_latest_prices();

- SECURITY DEFINER with restricted search_path.
- Public execution revoked.
- EXECUTE granted to alpdalli.
- Backend refresh permission disabled.
- Successful function test: 75.861 seconds.

Agreed automatic refresh schedule:
- 00:30 UTC
- 07:30 UTC

Cron installation and verification are assigned to Alp.

Backend SELECT permissions have been verified on
23 application tables and views, including the
materialized view.

Internal staging and audit tables remain restricted.
Application write permissions remain disabled pending
authentication and authorization integration.

Dedicated backend login and end-to-end API benchmarks
are assigned to Yake.
