# Backend ↔ other teams

What the backend consumes, what it produces, and what is still open.
Owner: Yake (Backend & API). Updated 2026‑11‑28 (shared database integration).

## Fatima — database (Team 03)

**Using now:** the `pricematch` schema on the shared inflation database (server 195, database `enf`),
as documented in [`../database/handover/BACKEND_INTEGRATION.md`](../database/handover/BACKEND_INTEGRATION.md).
The standalone `pricematch_db` and migrations 000–002 are gone from the backend.

| Backend reads / writes | Database object |
|---|---|
| product list, search | `mv_catalog_browse` (one row per canonical product with `offer_count`, `retailer_count`, `in_stock_count`, cheapest `latest_price` / `price_date` / `in_stock`; migration 020, refreshed with `mv_combined_latest_prices`). A `retailer_id` filter aggregates that store's rows of `mv_combined_latest_prices` instead |
| product detail, brands, `variant` | `v_canonical_products` (`id`, `name`, `brand`, `model`, `variant`, `barcode`, `image_url`, `category_id`) |
| superseded product ids | `product_canonical_map` (`original_product_id` → `canonical_product_id`); favorites and alerts are stored on the canonical id |
| categories, recursive filter, counts | `categories` (`id`, `parent_id`, `name`, `slug`, `is_active`, `sort_order`) |
| offers, retailer, specs, latest price | `mv_combined_latest_prices` (one row per listing; materialized copy of `v_combined_latest_prices`, refreshed after the daily load) |
| price history | `v_combined_price_history` |
| retailers list | distinct `retailer_id` / `retailer_name` / `retailer_website` from `mv_combined_latest_prices` |
| favorites | `favorites` (`user_id`, `product_id`, `created_at`) — read, insert, delete |
| alerts | `price_alerts` (all columns) — read, insert, update `is_active` / `last_triggered_at`, delete |
| alert events | `alert_events` — one insert per alert and `price_date` when an alert is found triggered; `delivery_status` stays `pending` |
| financial services | `v_financial_latest_fees`, `v_financial_fee_history`, `v_financial_comparisons` (read only; `v_financial_services` is covered by the latest-fees view) |
| inflation catalog | `v_inflation_classified_catalog`, `v_inflation_price_history` (read only; the latest price is fetched for the current page instead of calling `get_inflation_latest_price`) |

The ORM (`app/models.py`) mirrors those tables; `app/views.py` declares the two views.
`DB_SCHEMA=pricematch` is put on the connection's `search_path`, so nothing is hard-coded.
The API never reads `raw_prices` directly, never runs migrations or importers, and never merges products.

**Checked against your export:** `pricematch_schema.sql` was applied on a local PostgreSQL 16 with stub
`public.users / retailers / sources / raw_products / raw_prices` tables and the API ran against it
(retailer via `sources.retailer_id` and via `retailer_mappings`, inflation prices and `sample_prices`,
nullable prices, missing categories, favorites and alert events).

**Open with you:**


1. **User identity.** `favorites.user_id` / `price_alerts.user_id` reference `public.users`. The API takes a
   `user_id` UUID and answers `404` for an unknown one; how the frontend gets that UUID (login) is yours to
   decide with Isah. Until then the endpoints can be tested with an existing `public.users.id`.
2. **Alert events on read.** The API records an `alert_events` row the first time it sees a triggered alert for a
   given `price_date`. If you would rather have a job do that, it is one function (`services/alerts.py:_record_event`).
3. **Read access to 195** for integration tests against real data.
4. **Financial comparisons** are shown as candidates with `decision` and `passes_basic_fee_checks`, never as verified
   matches; service ids are kept apart from product ids and are not accepted by favorites or alerts.
5. **Inflation catalog** is served as a separate `/inflation/...` resource keyed by `raw_product_id`, with
   `integration_status`, `classification_status` and the mapped `category`; raw ids are refused by favorites and
   alerts. Offset pagination for now; cursor pagination can follow if the 500k rows make deep pages slow.
6. Later, for search quality: `pg_trgm` + GIN index on `products.name` (the existing `to_tsvector` index is not used yet).
7. **Bulk speed** (measured from outside on 195, 10 Dec, 368k products / 368k listings, 1.66M inflation records).
   The product list is a page of `mv_catalog_browse` whose default index matches the relevance order
   (`retailer_count desc, length(name), latest_price, product_id`); the total is a second plain count. Product
   list 0.1–0.3 s, by category 0.2–0.4 s, text search 0.8 s, by store 0.5 s, detail 0.1 s, categories 0.5 s,
   brands 0.6 s, retailers 1.2 s (the last three still group the whole `mv_combined_latest_prices` /
   `v_canonical_products`). Before migration 020 the same list took 20–25 s, because every request aggregated
   the 462 MB `mv_combined_latest_prices` on a 2 GB server. The two new views must be refreshed after
   `mv_combined_latest_prices`, in the order `mv_product_offer_summary`, `mv_catalog_browse`
   (`refresh_latest_prices()` does not do that yet). The inflation catalog reads
   `v_inflation_classified_catalog`, two thirds of it over `postgres_fdw`: filtered by `raw_category` 1.7 s, by
   text 5.5 s, unfiltered first page 39 s (count 22 s plus an external sort of `raw_products`). Count and page
   stay two plain queries there, because a `count(*) over ()` would materialize the whole union. The remaining fix
   is the same as for prices: a materialized copy of the view with indexes on `(product_name, raw_product_id)`,
   `raw_category`, `retailer_id` and `coicop_code`, refreshed with `mv_combined_latest_prices`.

## Umut & Esra — data (Team 01)

Your spec files and daily prices now reach the API through Fatima's importers and the shared `raw_prices`;
the backend no longer loads CSVs itself (the old `scripts/seed_demo_data.py` is removed). What the API shows from your data:
`listing_key` (as `listing_id`), `title`, `product_url`, `image_url`, `item_condition`, `in_stock`, `last_seen_at`,
and the parsed `listing_specs` (`brand`, `model_code`, `color`, `storage_gb`, …) as `specs` on every offer.
Empty `in_stock` is shown as `unknown`, never as in stock; a listing without a price is shown with `price: null`.

## Iftikhar & Poyraz — matching (Team 02)

Products are shown exactly as stored in `products` / `listings.product_id`. When your approved matches move a
listing to a canonical product (Fatima's `match_reviews` integration), the API picks it up with no code change:
`offer_count`, `retailer_count`, `is_lowest` and the history series are computed per `product_id`.
The API does not merge by `model_code` or anything else on its own.

## Isah — frontend (Team 04)

* Everything you need is in [`API.md`](API.md); the interactive version is `/docs`.
* Search page → `GET /api/v1/products?q=…&page=…`; filter menus → `/categories`, `/brands`, `/retailers`.
* Product page → `GET /api/v1/products/{id}` (offers already sorted, `is_lowest` flagged, `product_url` is the "go to store" link).
* Price chart → `GET /api/v1/products/{id}/history?days=30` (one point per observation date, `recorded_at` is a date).
* **Changes with the shared database (28 Nov):**
  * `retailer.retailer_id` is a string (`beymen`), `brand` is `{"name": "Apple"}` without an id, `brand` and `category` can be `null`.
  * Filter by brand with `?brand=apple` (there is no `brand_id`).
  * `price` on an offer can be `null` (no recorded price yet); show "fiyat yok" and keep the store link.
  * Every price has a `price_date`; offers also have `price_age_days`. Show the date next to the price, it is not a live quote.
  * Use `stock_status` (`in_stock` / `out_of_stock` / `unknown`) for the stock badge; `unknown` must not be shown as "stokta".
  * Favorites and alerts take the signed-in user's `user_id` (UUID). Login is being coordinated with Fatima.
  * The inflation study's records live under `/api/v1/inflation/catalog` with `raw_product_id`; show `latest_price.price_date`, treat `raw_only` records as not comparable with core offers, and never send a `raw_product_id` to favorites or alerts.
  * Card fees live under `/api/v1/financial/...` with their own `service_id`; a fee can be `0.00` (valid) or `null` (not recorded), `fee.currency` can be `null`. Comparison candidates must be labelled as candidates unless `passes_basic_fee_checks` is true.
* Errors always have `error.code`; switch on it, show `error.message`.
* CORS is open in dev. Tell me the deployed origin and I will put it in `CORS_ORIGINS`.

## Ayşe — integration & deployment (Team 04)

* Run instructions: `backend/README.md`. Secrets only through `.env` / environment; `.env.example` lists them. The database credentials for 195 must never be committed.
* Tests: `cd backend && pytest` (SQLite, no services) — the workflow `.github/workflows/backend-tests.yml` runs this and the same suite on a PostgreSQL service container (`TEST_DATABASE_URL`).
* Smoke test for the integrated build: `GET /health` → 200, `GET /api/v1/products?q=iphone` → `meta.total_items > 0`, `GET /api/v1/products/{first id}` → `offers` non‑empty, `GET /api/v1/retailers` → 8 retailers.
* Hosting: plain ASGI service (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) with `DATABASE_URL` pointing at server 195 and `DB_SCHEMA=pricematch`.
