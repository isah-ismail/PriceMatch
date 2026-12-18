# PriceMatch Backend API (Team 03 — Yake)

FastAPI service that sits between the shared inflation database (Fatima's
`pricematch` schema on server 195) and Isah's frontend. It answers: *which
products match my search?*, *who sells this product and for how much?*, *how did
its price change?*, keeps each user's favorites and price alerts, and lists the
banks' annual card fees with their comparison candidates, and lets the inflation
study's own catalog be browsed with its recorded prices.

| | |
|---|---|
| Framework | FastAPI + SQLAlchemy 2 + psycopg 3, Python 3.12 |
| Database | PostgreSQL 16, database `enf`, schema `pricematch` on server 195 (owned by the database team, see [`../database/handover`](../database/handover/BACKEND_INTEGRATION.md)) |
| Contract | [`API.md`](API.md) — every endpoint with sample requests/responses |
| Other teams | [`INTEGRATION.md`](INTEGRATION.md) — what the backend needs from / gives to each team |
| Interactive docs | `http://127.0.0.1:8000/docs` once running |

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness + database check |
| GET | `/api/v1/products` | Search with filters, sort, pagination |
| GET | `/api/v1/products/{id}` | Product + all offers, cheapest first |
| GET | `/api/v1/products/{id}/offers` | Offers only (sort, in-stock filter) |
| GET | `/api/v1/products/{id}/history` | Recorded price history per offer |
| GET | `/api/v1/categories` · `/brands` · `/retailers` | Filter lists with counts |
| GET / POST / DELETE | `/api/v1/favorites` | Favorite products per `user_id` |
| GET / POST / PATCH / DELETE | `/api/v1/alerts` | Price alerts; `triggered` when the watched price reaches the target |
| GET | `/api/v1/financial/services`, `/services/{id}`, `/services/{id}/history`, `/services/{id}/comparisons`, `/providers` | Annual card fees of the banks with comparison candidates |
| GET | `/api/v1/inflation/catalog`, `/catalog/{raw_product_id}`, `/catalog/{raw_product_id}/history` | The inflation study's ~500k records with recorded prices |

All errors share one envelope: `{"error": {"code", "message", "details"}}`.

## How the data is read

| API concept | Database object |
|---|---|
| product (`product_id`) | `pricematch.v_canonical_products` (`id`, `name`, `brand` text, `model`, `variant`, `category_id`); the list endpoint pages `pricematch.mv_catalog_browse` (one indexed row per canonical product with offer counts and the cheapest listing); a superseded id is resolved through `pricematch.product_canonical_map` |
| offer (`offer_id`, `listing_id`) | `pricematch.listings` (`id`, `listing_key`) through `pricematch.mv_combined_latest_prices` (materialized `v_combined_latest_prices`), which adds the retailer, the specs (`listing_specs`) and the latest recorded price with its date |
| price history | `pricematch.v_combined_price_history` (shared inflation prices + separately imported prices) |
| category | `pricematch.categories` (`parent_id` hierarchy, any depth) |
| retailer (`retailer_id` text) | shared `public.retailers` via the view |
| favorites, alerts | `pricematch.favorites`, `price_alerts`, `alert_events`; `user_id` references `public.users` |
| inflation record (`raw_product_id`) | `pricematch.v_inflation_classified_catalog`, `v_inflation_price_history` (read only, latest price fetched per page) |
| financial service (`service_id`) | `pricematch.v_financial_latest_fees` (service + latest fee), `v_financial_fee_history`, `v_financial_comparisons` (candidates, `decision`, `passes_basic_fee_checks`) |

The ORM in `app/models.py` mirrors the tables the API writes or joins; `app/views.py`
declares the views and the canonical map. The API never reads `public.raw_prices` directly and never
merges products across retailers (that is the matching team's integration).

## Run it locally

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # put the server 195 connection string in DATABASE_URL
uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000/docs>. `requests.http` has ready-made calls
(VS Code *REST Client* / JetBrains HTTP client). Database credentials live only
in `.env`, which is git-ignored.

### Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/enf` | SQLAlchemy URL of the shared database |
| `DB_SCHEMA` | `pricematch` | Schema put on the connection's `search_path` (leave empty for none) |
| `CORS_ORIGINS` | `*` | Comma-separated browser origins allowed to call the API |
| `DEFAULT_PAGE_SIZE` / `MAX_PAGE_SIZE` | `20` / `100` | Pagination |

## Tests

```bash
pytest                       # 46 tests on an in-memory SQLite copy of the schema, < 1 s
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/pricematch_test pytest   # same tests on PostgreSQL
```

The fixture builds the `pricematch` tables from the ORM and stand-ins for the two
views with the same column names, and covers: nullable prices, products without
category or brand, text retailer ids, three-level categories, per-store filtering,
history, cross-retailer comparison, favorites and alert events. The GitHub Actions
workflow `.github/workflows/backend-tests.yml` runs both on every push/PR that
touches the backend.

The service was also exercised against the database team's real schema export
(`database/handover/pricematch_schema.sql` applied on a local PostgreSQL with stub
`public.*` tables) to check the view column names and types.

## Layout

```
backend/
  app/
    main.py            FastAPI app factory, CORS, routers
    config.py          Settings from .env / environment
    database.py        engine + session dependency (search_path = DB_SCHEMA)
    models.py          ORM mirror of the pricematch tables the API uses
    views.py           read-only declarations of the price, canonical-product and financial views
    schemas.py         Pydantic request/response models (= JSON contract)
    errors.py          one error envelope for 404 / 422 / 500 / 503
    routers/           health, products, catalog, favorites, alerts, financial, inflation (thin HTTP layer)
    services/          SQL queries (search, offers, history, catalog lists, favorites, alerts, financial, inflation)
  tests/               pytest + FastAPI TestClient
  API.md  INTEGRATION.md  requests.http  .env.example  requirements.txt
```

## Status

| Topic | State |
|---|---|
| Search, filters, sort, pagination | done on the new schema; relevance ranking is a heuristic (pg_trgm later) |
| Offers with latest recorded price, observation date, specs, three-state stock | done |
| Price history from the combined views | done |
| Recursive categories, text retailer ids, nullable brand / category / price | done |
| Favorites and alerts on the database team's tables | done; the `user_id` has to come from a login that is still being coordinated |
| Financial services (migration 014): fees with observation date, zero fees, unknown currency, comparison candidates | done |
| Inflation catalog (migrations 015–016): classified records, latest price, history | done |
| Live test against server 195 | waiting for read access |
| Canonical cross-retailer grouping | read from `v_canonical_products` / `product_canonical_map` (first integration, 49 smartphone groups); the API merges nothing itself |
