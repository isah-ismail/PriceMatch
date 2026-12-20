# Expanded Inflation Catalog Integration

Migration: 015_inflation_catalog.sql
Deployment: 2026-11-28
Database: enf
Schema: pricematch

## Verified deployment results

- 498,982 source-backed catalog records
- 18,684 core-linked records
- 480,298 raw-only records
- Approximately 19.23 million historical price observations
- 50,278 existing inflation catalog associations

## Database interfaces

- v_inflation_catalog
- v_inflation_unlinked_catalog
- v_inflation_price_history
- v_inflation_coverage
- get_inflation_latest_price(raw_product_id, category)

## Architecture

The integration uses views over the shared inflation database.
Raw records and historical prices are not duplicated.

Inflation catalog associations represent generic product
groups and must not be treated as exact commercial matches.

## Performance

Observed single-session database query times:

- Food search: 960 ms
- Clothing search: 714 ms
- Housing browsing: 231 ms
- Search with 20 latest prices: 1.68 seconds
- Individual latest price: 9.2 ms
- Individual recent price history: 2.4 ms

These are initial benchmarks, not concurrency tests.

## Backend requirements

- Use raw_product_id for source-backed record identity.
- Keep raw identities separate from core product identities.
- Use bounded queries and cursor-based pagination.
- Select a limited result page before retrieving prices.
- Return observation dates and price age.
- Do not assume stock availability or currency.
- Do not compare different pack sizes as identical products.
- Raw-only records do not yet support core favorites or alerts.
- Housing and service observations require separate semantics.

## Deployment safety

The migration was validated in a rollback transaction before
permanent deployment. Existing core records remained unchanged.

Do not rerun the migration on the deployed database.
