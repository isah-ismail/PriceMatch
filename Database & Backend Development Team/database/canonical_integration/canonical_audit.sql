INSERT INTO pricematch.canonical_listing_audit (
    listing_id,
    original_product_id,
    original_category_id,
    matching_run_id,
    original_product_updated_at,
    original_listing_specs
)
SELECT
    l.id,
    p.id,
    p.category_id,
    14,
    p.updated_at,
    to_jsonb(s)
FROM candidates c
JOIN pricematch.products p ON p.id=c.product_id
JOIN pricematch.listings l ON l.product_id=p.id
JOIN pricematch.listing_specs s ON s.listing_id=l.id;

SELECT count(*) AS audited_listings
FROM pricematch.canonical_listing_audit;
