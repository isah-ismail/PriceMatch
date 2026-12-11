# PriceMatch API contract (v1)

Base URL (local): `http://127.0.0.1:8000`. Product, catalog, financial and inflation endpoints are `GET`;
favorites and alerts also take `POST` / `PATCH` / `DELETE`. Everything returns JSON.
Prices are strings with two decimals (`"17999.00"`) so that nothing is lost to
floating point; `currency` is ISO‑4217 (`TRY`). Dates are `YYYY-MM-DD`, timestamps
ISO‑8601 with timezone. Interactive version: `/docs`.

Data comes from the shared inflation database (`pricematch` schema). Field names
are kept from the first version of this contract even where the database column
is called differently: `product_id` is `products.id`, `offer_id` is `listings.id`,
`retailer_id` is the shared retailer's text id (`beymen`, `samsung`, `pozitifteknoloji`).

## Error envelope

Every non‑2xx response:

```json
{
  "error": {
    "code": "not_found",
    "message": "Product 42 not found",
    "details": null
  }
}
```

| HTTP | `code` | When | `details` |
|---|---|---|---|
| 404 | `not_found` | unknown product / alert / user id, unknown route | `null` |
| 422 | `validation_error` | bad query, path or body parameter | list of `{field, in, message, type}` |
| 503 | `service_unavailable` | database unreachable (`/health`) | exception class name |
| 500 | `internal_error` | unexpected | `null` |

Example 422:

```json
{"error": {"code": "validation_error", "message": "Request validation failed",
  "details": [{"field": "page", "in": "query", "message": "Input should be greater than or equal to 1", "type": "greater_than_equal"}]}}
```

---

## `GET /health`

```json
{"status": "ok", "database": "ok", "version": "0.5.0"}
```
`503` with the error envelope if the database cannot be reached.

---

## Prices are observations

A price in this API is the **latest recorded observation** for a listing, not a live
quote. Every price comes with its `price_date`; offers also carry `price_age_days`
and `price_source` (`shared_inflation` = the inflation study's daily scrape,
`recorded_sample` = prices imported separately). A listing may have **no recorded
price yet**: then `price` is `null`, never `0`. A recorded price does not mean the
item is in stock: stock is reported separately as `in_stock` / `stock_status`.

---

## `GET /api/v1/products` — search

| Query param | Type | Default | Notes |
|---|---|---|---|
| `q` | string ≤200 | — | Every word must match name, brand, model code or variant (case‑insensitive). `iphone 17 pro 256` |
| `category_id` | int ≥1 | — | The category and all of its descendants (any depth) |
| `brand` | string | — | Exact brand name, case‑insensitive (`apple`) |
| `retailer_id` | string | — | Only products this store sells. `lowest_price`, `offer_count`, `retailer_count` and the price filters then use **that store's offers only** |
| `min_price`, `max_price` | decimal ≥0 | — | Applied to `lowest_price`; `min > max` → 422 |
| `in_stock` | bool | — | `true`: has ≥1 offer with `in_stock == true`; `false`: no confirmed in‑stock offer (unknown stock does not count) |
| `sort` | `relevance` · `price_asc` · `price_desc` · `name_asc` · `name_desc` | `relevance` | Products without a price go last in price sorts |
| `page` | int ≥1 | 1 | |
| `page_size` | int ≥1 | 20 | Capped at 100 |

Response `200`:

```json
{
  "items": [
    {
      "product_id": 2909,
      "name": "iPhone 17 Pro 256GB Kozmik Turuncu",
      "brand": {"name": "Apple"},
      "category": {"category_id": 12, "name": "iPhone 17 Pro", "parent_category_id": 9},
      "model": "MG8Q4TU/A",
      "variant": "256 GB · Kozmik Turuncu",
      "image_url": "https://www.pt.com.tr/wp-content/uploads/....webp",
      "lowest_price": "122679.38",
      "price_date": "2026-11-23",
      "stock_status": "unknown",
      "currency": "TRY",
      "offer_count": 3,
      "retailer_count": 3
    }
  ],
  "meta": {"page": 1, "page_size": 20, "total_items": 15, "total_pages": 1, "has_next": false, "has_prev": false}
}
```

* `lowest_price` = cheapest **recorded** price among offers whose `in_stock` is not `false`. `null` when no offer has a price. `price_date` is when that price was observed.
* `stock_status` tells what that lowest offer reported: `in_stock` or `unknown`. `null` when there is no price. Show "stok bilgisi yok" for `unknown`, never "stokta".
* `brand` and `category` may be `null`: products with missing brand or category still appear in search.
* `image_url` falls back to a listing's image when the product has none; may still be `null`.
* An empty result is `200` with `items: []`, never `404`.

Examples:

```
/api/v1/products?q=galaxy%20s25&sort=price_asc
/api/v1/products?category_id=9&min_price=40000&max_price=60000&page=2&page_size=12
/api/v1/products?retailer_id=beymen&in_stock=true
/api/v1/products?brand=apple
```

---

## `GET /api/v1/products/{product_id}` — product + offers

`404` if unknown; `422` if the id is not a positive integer. When the matching team
has merged this product into another one, the id resolves to the **canonical**
product: the response (and `/offers`, `/history`) carries the canonical `product_id`,
so the frontend should use the id it gets back. Superseded products do not appear
in search.

```json
{
  "product_id": 2909,
  "name": "iPhone 17 Pro 256GB Kozmik Turuncu",
  "brand": {"name": "Apple"},
  "category": {"category_id": 12, "name": "iPhone 17 Pro", "parent_category_id": 9},
  "model": "MG8Q4TU/A",
  "variant": "256 GB · Kozmik Turuncu",
  "barcode": null,
  "image_url": "https://www.pt.com.tr/wp-content/uploads/....webp",
  "lowest_price": "122679.38",
  "price_date": "2026-11-23",
  "stock_status": "unknown",
  "currency": "TRY",
  "offer_count": 3,
  "retailer_count": 3,
  "offers": [
    {
      "offer_id": 5120,
      "retailer": {"retailer_id": "beymen", "name": "Beymen"},
      "retailer_product_id": "1865304",
      "listing_id": "BEYMEN-1865304",
      "retailer_product_name": "Apple iPhone 17 Pro 256GB",
      "condition": "new",
      "product_url": "https://www.beymen.com/tr/p_x_1865304",
      "price": "119999.00",
      "price_date": "2026-11-28",
      "price_age_days": 0,
      "price_source": "shared_inflation",
      "currency": "TRY",
      "in_stock": false,
      "stock_status": "out_of_stock",
      "last_updated": "2026-11-28T09:00:00Z",
      "is_lowest": false,
      "specs": {"brand": null, "model_code": null, "family": null, "color": null, "storage_gb": null, "ram_gb": null,
                "screen_size_in": null, "capacity": null, "processor": null, "connectivity": null, "is_bundle": null}
    },
    {
      "offer_id": 5121,
      "retailer": {"retailer_id": "samsung", "name": "Samsung"},
      "retailer_product_id": "X1",
      "listing_id": "SAMSUNG-X1",
      "retailer_product_name": "iPhone 17 Pro 256GB",
      "condition": "new",
      "product_url": null,
      "price": "122679.38",
      "price_date": "2026-11-23",
      "price_age_days": 5,
      "price_source": "recorded_sample",
      "currency": "TRY",
      "in_stock": null,
      "stock_status": "unknown",
      "last_updated": "2026-11-28T09:00:00Z",
      "is_lowest": true,
      "specs": {"brand": "Apple", "model_code": "MG8Q4TU/A", "family": null, "color": "Kozmik Turuncu", "storage_gb": 256, "ram_gb": null,
                "screen_size_in": null, "capacity": null, "processor": null, "connectivity": null, "is_bundle": null}
    }
  ]
}
```

* `offers` are sorted by price ascending **including** out‑of‑stock ones, so the UI can grey them out; offers without a recorded price come last.
* Exactly one offer has `is_lowest: true` (the cheapest priced one with `in_stock != false`), or none.
* `condition`: `new` · `used` · `display` · `refurbished` · `unknown`.
* `in_stock`: `true` / `false` / `null` (store did not say). `stock_status` says the same as a word: `in_stock` / `out_of_stock` / `unknown`.
* `listing_id` is the data team's listing key (`BEYMEN-1865304`); `offer_id` is the database id.
* `specs` are the listing's parsed specifications; every field may be `null`.

---

## `GET /api/v1/products/{product_id}/offers`

Same offer objects as above, as a bare list.

| Query param | Default | Notes |
|---|---|---|
| `sort` | `price_asc` | or `price_desc` |
| `in_stock_only` | `false` | keep only offers with `in_stock == true` (unknown stock is dropped too) |

---

## `GET /api/v1/products/{product_id}/history`

| Query param | Default | Notes |
|---|---|---|
| `days` | 30 | 1…365 |
| `retailer_id` | — | only that store's offers, e.g. `pozitifteknoloji` |

```json
{
  "product_id": 2909,
  "days": 14,
  "series": [
    {
      "offer_id": 5120,
      "retailer": {"retailer_id": "beymen", "name": "Beymen"},
      "currency": "TRY",
      "points": [
        {"recorded_at": "2026-11-27", "price": "121999.00", "price_source": "shared_inflation"},
        {"recorded_at": "2026-11-28", "price": "119999.00", "price_source": "shared_inflation"}
      ]
    }
  ]
}
```

One series per offer, points oldest → newest, one point per observation date. An offer with no points in the window still appears with `points: []`.

---

## Catalog lists (for filter menus)

`GET /api/v1/categories` — active categories, parents first; `product_count` includes every descendant.

```json
[{"category_id": 9, "name": "Electronics & Communication", "slug": "electronics", "parent_category_id": null, "product_count": 112},
 {"category_id": 12, "name": "iPhone 17 Pro", "slug": "iphone-17-pro", "parent_category_id": 9, "product_count": 8}]
```

`GET /api/v1/brands` — brand names as stored on products (there is no brand table).

```json
[{"name": "Apple", "product_count": 950}]
```

`GET /api/v1/retailers`

```json
[{"retailer_id": "beymen", "name": "Beymen", "website_url": "https://www.beymen.com", "offer_count": 11840}]
```

---

## Favorites

Favorites and alerts belong to a user of the shared database (`public.users`). The
API takes that user's `user_id` (UUID); how the frontend obtains it (login) is
being coordinated with the database team. An unknown `user_id` answers `404`.

| Method | Path | Body / query | Response |
|---|---|---|---|
| GET | `/api/v1/favorites?user_id=…` | — | `200` list, newest first |
| POST | `/api/v1/favorites` | `{"user_id": "…", "product_id": 2909}` | `201` the favorite; `200` if it already existed; `404` unknown product or user |
| DELETE | `/api/v1/favorites/{product_id}?user_id=…` | — | `204`; `404` if not a favorite |

```json
[
  {
    "created_at": "2026-11-28T18:02:11Z",
    "product": {"product_id": 2909, "name": "iPhone 17 Pro 256GB Kozmik Turuncu", "brand": {"name": "Apple"},
                "category": {"category_id": 12, "name": "iPhone 17 Pro", "parent_category_id": 9}, "model": "MG8Q4TU/A",
                "variant": "256 GB · Kozmik Turuncu", "image_url": null, "lowest_price": "122679.38", "price_date": "2026-11-23",
                "stock_status": "unknown", "currency": "TRY", "offer_count": 3, "retailer_count": 3}
  }
]
```

## Price alerts

An alert says "tell me when this costs `target_price` or less". It watches the
product's `lowest_price`, or one offer's `price` when `listing_id` (an `offer_id`)
is given. The alert is evaluated every time it is read; `triggered` and
`observed_price` describe that evaluation. The first time an observation satisfies
the target, one `alert_events` row is recorded for that observation date
(`delivery_status: pending`); sending notifications is not implemented yet.

| Method | Path | Body / query | Response |
|---|---|---|---|
| GET | `/api/v1/alerts?user_id=…&active_only=false` | — | `200` list, newest first |
| POST | `/api/v1/alerts` | `{"user_id": "…", "product_id": 2909, "target_price": "120000", "listing_id": 5120, "currency": "TRY"}` (`listing_id`, `currency` optional) | `201` the alert; `404` unknown product or user; `422` if `target_price ≤ 0` or `listing_id` is not an offer of the product |
| PATCH | `/api/v1/alerts/{alert_id}?user_id=…` | `{"is_active": false}` | `200` pause / resume |
| DELETE | `/api/v1/alerts/{alert_id}?user_id=…` | — | `204` |

```json
{
  "alert_id": 3,
  "listing_id": null,
  "target_price": "123000.00",
  "currency": "TRY",
  "is_active": true,
  "triggered": true,
  "observed_price": "122679.38",
  "last_triggered_at": "2026-11-28T18:05:40Z",
  "created_at": "2026-11-28T18:05:40Z",
  "product": {"product_id": 2909, "name": "iPhone 17 Pro 256GB Kozmik Turuncu", "lowest_price": "122679.38", "price_date": "2026-11-23", "stock_status": "unknown", "currency": "TRY", "offer_count": 3, "retailer_count": 3, "brand": {"name": "Apple"}, "category": {"category_id": 12, "name": "iPhone 17 Pro", "parent_category_id": 9}, "model": "MG8Q4TU/A", "variant": "256 GB · Kozmik Turuncu", "image_url": null}
}
```

A paused alert is never `triggered`. An alert on a product without a recorded price has `observed_price: null` and stays `triggered: false`.
Another user's alert or favorite answers `404`, never someone else's data.

---

## Financial services (annual card fees)

Credit card fees from the banks (Akbank, DenizBank, Garanti BBVA) are a separate catalog:
`service_id` is **not** a product id and cannot be used with products, favorites or alerts.
A fee is the latest recorded observation (`fee.observation_date`); it may be missing
(`fee: null`), **zero is a valid fee**, and `fee.currency` is `null` when the source did not
state it (`currency_source` says where the currency came from).

### `GET /api/v1/financial/services`

| Query param | Notes |
|---|---|
| `q` | words to match in the service or card name |
| `retailer_id` | provider, e.g. `akbank` |
| `fee_type` | `annual_card_fee` · `club_membership_fee` |
| `card_role` | `primary` · `supplementary` · `not_applicable` |
| `fee_period` | `first_year` · `subsequent_years` · `unspecified` |
| `currency` | ISO code, e.g. `TRY` |
| `quality_status` | e.g. `clean` |
| `max_fee` | decimal ≥0 |
| `sort` | `fee_asc` (default, unpriced last) · `fee_desc` · `name_asc` |
| `page`, `page_size` | as for products |

```json
{
  "items": [
    {
      "service_id": 4123,
      "provider": {"retailer_id": "akbank", "name": "Akbank"},
      "name": "Axess Kart Yıllık Ücret",
      "original_name": "Axess Kart Yıllık Ücret (İlk Yıl)",
      "card_name": "Axess",
      "service_type": "Annual card fee",
      "service_variant": "Asıl Kart - İlk Yıl",
      "fee_type": "annual_card_fee",
      "card_role": "primary",
      "fee_period": "first_year",
      "category_id": 148,
      "quality_status": "clean",
      "review_reason": null,
      "application_status": "unknown",
      "product_url": "https://www.akbank.com/...",
      "fee": {"amount": "0.00", "currency": "TRY", "currency_source": "recorded_currency", "is_zero_fee": true,
              "observation_date": "2026-11-28", "fee_age_days": 0}
    }
  ],
  "meta": {"page": 1, "page_size": 20, "total_items": 477, "total_pages": 24, "has_next": true, "has_prev": false}
}
```

### `GET /api/v1/financial/services/{service_id}`

The service above plus `comparisons`: **candidates** found by the matching team, best first.
They are not verified equivalent offers. Show `decision` and `passes_basic_fee_checks`
(same fee type, card role, period and currency on both sides) and label anything that
does not pass as a candidate.

```json
{
  "service_id": 4123,
  "...": "fields as above",
  "comparisons": [
    {
      "comparison_id": 100,
      "other_service": {"service_id": 4310, "provider_name": "Garanti BBVA", "name": "Bonus Kart Yıllık Üyelik Ücreti",
                        "card_role": "primary", "fee_period": "first_year", "quality_status": "clean",
                        "fee": {"amount": "850.00", "currency": "TRY", "observation_date": "2026-11-25"}},
      "similarity": "0.8100",
      "decision": "comparable_service",
      "passes_basic_fee_checks": false
    }
  ]
}
```

### `GET /api/v1/financial/services/{service_id}/comparisons`

Same candidate objects as a bare list. `decision=comparable_service` and `passes_checks=true|false` filter them.

### `GET /api/v1/financial/services/{service_id}/history`

| Query param | Default | Notes |
|---|---|---|
| `days` | 365 | 1…730 |

```json
{"service_id": 4310, "days": 365,
 "points": [{"recorded_at": "2026-10-19", "amount": "800.00", "currency": "TRY", "currency_source": "recorded_currency", "is_zero_fee": false},
            {"recorded_at": "2026-11-25", "amount": "850.00", "currency": "TRY", "currency_source": "recorded_currency", "is_zero_fee": false}]}
```

### `GET /api/v1/financial/providers`

```json
[{"retailer_id": "akbank", "name": "Akbank", "service_count": 160}]
```

---

## Inflation catalog

The inflation study's own records (about 500k, all retailers and categories) are browsable
without copying them. Records are keyed by `raw_product_id`, which is **not** a product id and
is refused by favorites and alerts. A record linked to a core listing (`integration_status:
core_linked`) also carries the core `product_id` / `listing_id`; `raw_only` records exist only
here. `raw_category` is the source's two-digit division, not the product category; the mapped
PriceMatch category is `category` (null when `classification_status` is not `coicop_mapped`).
Prices are historical observations, never live offers.

### `GET /api/v1/inflation/catalog`

| Query param | Notes |
|---|---|
| `q` | words to match in product name, brand or product key |
| `category_id` | mapped PriceMatch category and all its sub-categories |
| `retailer_id` | e.g. `migros` |
| `raw_category` | two digits, e.g. `01` |
| `brand` | exact, case-insensitive |
| `integration_status` | `core_linked` · `raw_only` |
| `classification_status` | `coicop_mapped` · `missing_coicop` · `unmapped_coicop` |
| `page`, `page_size` | as for products; sorted by product name |

```json
{
  "items": [
    {
      "raw_product_id": 10000000001,
      "raw_category": "01",
      "retailer": {"retailer_id": "migros", "name": "Migros"},
      "product_name": "Sütaş Tam Yağlı Süt 1 L",
      "product_key": "sutas tam yagli sut 1 l",
      "variant_key": null,
      "brand": "Sütaş",
      "pack": {"qty": 1, "unit": "L"},
      "coicop_code": "01141",
      "category": {"category_id": 14, "name": "Food", "slug": "food"},
      "classification_status": "coicop_mapped",
      "integration_status": "raw_only",
      "listing_id": null,
      "product_id": null,
      "first_seen": "2026-09-29",
      "last_seen": "2026-11-28",
      "latest_price": {"price": "54.90", "price_date": "2026-11-28", "price_age_days": 0}
    }
  ],
  "meta": {"page": 1, "page_size": 20, "total_items": 498982, "total_pages": 24950, "has_next": true, "has_prev": false}
}
```

### `GET /api/v1/inflation/catalog/{raw_product_id}`

One record as above; `404` if unknown.

### `GET /api/v1/inflation/catalog/{raw_product_id}/history`

| Query param | Default | Notes |
|---|---|---|
| `days` | 30 | 1…730 |

```json
{"raw_product_id": 10000000001, "days": 30,
 "points": [{"recorded_at": "2026-11-27", "price": "52.50"}, {"recorded_at": "2026-11-28", "price": "54.90"}]}
```

---

## Conventions

* No authentication in the API yet; favorites and alerts are keyed by the shared database's `user_id`.
* CORS: configured by `CORS_ORIGINS` (default allow all during development).
* Versioned under `/api/v1`; breaking changes go to `/api/v2`.
* IDs in responses are database ids (`products.id`, `listings.id`, `categories.id`) and shared retailer ids; treat them as opaque.
* Cross-retailer grouping of listings into one product is the matching team's work. The API reads the catalog from `v_canonical_products` and resolves superseded ids through `product_canonical_map`; it never merges products itself.
