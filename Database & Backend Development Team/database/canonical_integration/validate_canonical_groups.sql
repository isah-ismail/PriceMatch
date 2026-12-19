CREATE TEMP TABLE group_validation AS
SELECT
    c.model_code,
    count(DISTINCT p.id) AS products,
    count(DISTINCT l.id) AS listings,
    count(DISTINCT s.storage_gb) AS storage_variants,
    count(DISTINCT lower(trim(s.color_group)))
        AS color_variants,
    count(DISTINCT s.ram_gb) AS ram_variants,
    count(DISTINCT s.is_bundle) AS bundle_variants,
    count(DISTINCT l.currency) AS currencies,
    count(DISTINCT l.item_condition) AS conditions,
    count(DISTINCT s.family) AS families,
    count(DISTINCT nullif(trim(p.barcode),''))
        AS barcodes,
    count(*) FILTER (
        WHERE s.storage_gb IS NULL
           OR nullif(trim(s.color_group),'') IS NULL
    ) AS incomplete
FROM candidates c
JOIN pricematch.products p ON p.id=c.product_id
JOIN pricematch.listings l ON l.product_id=p.id
JOIN pricematch.listing_specs s ON s.listing_id=l.id
GROUP BY c.model_code;

SELECT *
FROM group_validation
WHERE storage_variants <> 1
   OR color_variants <> 1
   OR ram_variants > 1
   OR bundle_variants > 1
   OR currencies <> 1
   OR conditions <> 1
   OR families > 1
   OR barcodes > 1
   OR incomplete > 0;

DO $$
BEGIN
    IF (SELECT count(*) FROM group_validation) <> 49
       OR (SELECT sum(listings) FROM group_validation) <> 105
       OR EXISTS (
        SELECT 1 FROM group_validation
        WHERE storage_variants <> 1
           OR color_variants <> 1
           OR ram_variants > 1
           OR bundle_variants > 1
           OR currencies <> 1
           OR conditions <> 1
           OR families > 1
           OR barcodes > 1
           OR incomplete > 0
    ) THEN
        RAISE EXCEPTION 'Group-level validation failed';
    END IF;
END $$;
