# Canonical Product Integration

Status: Applied and verified on server 195 on 2026-11-28.

## Results

- 49 canonical smartphone groups
- 56 superseded product IDs mapped
- 105 audited retailer listings
- 9 listing metadata repairs
- 35,343 stored products
- 35,287 visible products
- 35,349 preserved listings
- Zero incorrect listing assignments

## Architecture

Use pricematch.v_canonical_products for catalog browsing.

Use pricematch.product_canonical_map to resolve superseded
product IDs to canonical IDs.

Use pricematch.v_combined_latest_prices for retailer offers.

Use pricematch.v_combined_price_history for historical prices.

The original product records, listing IDs, matching predictions,
reviews and price observations are preserved.

## Integration safety

This is a one-time integration batch based on matching run 14.

canonical_dry_run.sql is the complete tested transaction.
It includes schema creation, metadata repairs, audit records,
validation, integration and a final ROLLBACK.

It must not be rerun against the already integrated database.

Migration 013 contains the permanent schema definitions.
The component scripts require the original pre-integration state
and temporary tables created by the transaction.

Do not execute the component scripts independently in production.

## Limitations

Only validated exact manufacturer-code groups were integrated.
Attribute-only matches and uncertain matches remain unresolved.

Multiple listings from the same retailer may exist.
Some listings have no recorded price.
Historical sample prices must not be presented as live prices.

Original metadata and listing assignments are preserved in
pricematch.canonical_listing_audit.
