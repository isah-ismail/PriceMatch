# PriceMatch Database Status

Date: November 28, 2026

## Deployment

Database: enf
Schema: pricematch
PostgreSQL: 16
Latest deployed migration: 016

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
- Shared inflation catalog integration
- Historical and latest recorded price retrieval
- Category-aware inflation discovery
- Favorites and price alert database structures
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
| Inflation catalog records | 498982 |
| Classified inflation records | 319247 |
| Unclassified inflation records | 179735 |
| Core-linked inflation records | 18684 |
| Raw-only inflation records | 480298 |

The shared inflation database contains approximately
19.23 million historical price observations based on
PostgreSQL statistics, not an exact row count.

## Validation

All 126 constraints are validated.
All 63 indexes are valid and ready.
Every core listing has a specification record.
No listings reference superseded canonical products.

## Limitations

Inflation observations are not guaranteed live offers.
Raw-only records are not verified exact-product matches.
Raw-only favorites and alerts are not implemented.
Missing classifications are preserved rather than guessed.
Financial comparison candidates are not verified equivalents.
Distributed category connectivity remains outstanding.
Backend and frontend integration testing remains pending.
Backups have been created but not restoration-tested.

## Authoritative references

- handover/pricematch_schema.sql
- handover/schema_columns.csv
- handover/view_definitions.csv
- handover/BACKEND_INTEGRATION.md
- migrations/
