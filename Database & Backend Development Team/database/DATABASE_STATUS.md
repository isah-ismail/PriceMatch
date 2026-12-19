# PriceMatch Database Status

Date: November 29, 2026

## Deployment

- Database server: 195
- Database: enf
- Schema: pricematch
- PostgreSQL: 16
- Latest deployed migration: 018
- Distributed servers: 195, 119, 201, 88
- Distributed category coverage: all 13 categories

## Completed implementation

- Relational database architecture
- Product and retailer listing identities
- Product specifications
- Category hierarchy and COICOP mappings
- Cleaned catalog ingestion
- Extended grocery catalog integration
- Matching prediction and review storage
- Audited canonical smartphone integration
- Financial services and fee history
- Indexed financial comparison relationships
- Distributed inflation catalog integration
- Historical and latest recorded price retrieval
- Category-aware inflation discovery
- Favorites and price alert database structures
- Latest-price query optimization
- Backend integration documentation
- Schema exports and migration scripts
- Transactional validation and backups

## Verified database metrics

| Metric | Count |
|---|---:|
| Tables | 20 |
| Views | 18 |
| Validated constraints | 126 |
| Valid indexes | 63 |
| Stored products | 35343 |
| Visible canonical products | 35287 |
| Retailer listings | 35349 |
| Listing specifications | 35349 |
| Recorded sample prices | 12557 |
| Matching predictions | 766 |
| Manual comparison pairs | 850 |
| Pending match reviews | 155 |
| Canonical mappings | 56 |
| Audited canonical listings | 105 |
| Financial services | 477 |
| Financial comparisons | 52232 |
| Distributed inflation catalog records | 1644694 |
| Core-linked inflation records | 18684 |
| Raw-only inflation records | 1626010 |
| Distributed categories | 13 |
| Connected database servers | 4 |

Core integrity metrics were validated on November 28.
Distributed catalog counts were verified on November 29.
Counts represent snapshots and may increase during ingestion.

## Distributed category ownership

| Server | Categories | Raw product records |
|---|---|---:|
| 195 | 01, 03, 04 | 528812 |
| 119 | 02, 06, 09, 10, 11, 12 | 472749 |
| 201 | 05, 13 | 477386 |
| 88 | 07, 08 | 165747 |
| Total | All 13 | 1644694 |

Migration 017 integrates the shared distributed views
without duplicating the underlying historical datasets.

## Automatic ingestion

Server 119 has an enabled and active systemd timer.

Scheduled execution times:
- 23:30 UTC
- 06:30 UTC

These correspond to 02:30 and 09:30 in Turkey.

The ingestion script uses flock to prevent overlapping runs.
The first automatic execution remains to be verified.

## Latest-price optimization

Migration 018 replaces repeated combined-history searches
with separate indexed latest-price lookups.

Shared inflation observations retain priority over
recorded sample observations on identical dates.

Validation:
- 102 listings compared
- Zero price mismatches
- 100 latest-price lookups completed in approximately 261 ms
- Existing view structure preserved

## Backend integration testing

All 46 automated backend tests passed.

Live read-only API tests after Migration 018:

| Endpoint | HTTP status | Response time |
|---|---:|---:|
| Products | 200 | 83.76s |
| Product details | 200 | 0.46s |
| Product offers | 200 | 0.39s |
| Product history | 200 | 0.70s |
| Retailers | 200 | 20.77s |

Individual product operations completed in under one second.
Bulk product and retailer queries require further optimization.

The dedicated backend role has the required initial catalog
read grants. Direct login verification remains pending.

## Limitations

- Inflation observations are not guaranteed live offers.
- Raw-only records are not verified exact-product matches.
- Raw-only favorites and alerts are not implemented.
- Distributed classification totals have not been recomputed.
- Missing classifications are preserved rather than guessed.
- Financial comparison candidates are not verified equivalents.
- Bulk catalog and inflation API performance requires optimization.
- Authentication and user-specific API authorization remain pending.
- Frontend end-to-end integration remains pending.
- First automatic ingestion execution remains unverified.
- PostgreSQL automatic startup after reboot remains untested.
- Backups are archive-readable but not restoration-tested.

## Authoritative references

- handover/pricematch_schema.sql
- handover/schema_columns.csv
- handover/view_definitions.csv
- handover/BACKEND_INTEGRATION.md
- migrations/

## November 30 - Performance and deployment update

- Both scheduled ingestion executions on 119 succeeded.
- Migration 019: materialized latest-price view deployed.
- Migration 020: secure refresh function deployed.
- Migration 021: backend read permissions deployed.
- 35,349 materialized listings.
- 31,241 listings with recorded prices.
- Four additional indexes.
- 29 MB materialized view storage.
- Zero mismatches across 100 sampled listings.
- Individual product offers query: 2.242 ms.
- Full listing count: 34.466 ms.
- Concurrent refresh verified.
- Secure refresh function verified.
- Backend read permissions verified on 23 objects.

Remaining integration:
- Alp: automatic refresh cron configuration.
- Yake: backend deployment and API benchmarks on 195.
- Uraz: external API access configuration.
- Frontend team: API and authentication integration.
