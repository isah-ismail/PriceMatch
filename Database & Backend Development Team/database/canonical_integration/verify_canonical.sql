DO $$
BEGIN
    IF (SELECT count(*)
        FROM pricematch.product_canonical_map) <> 56
    THEN
        RAISE EXCEPTION 'Unexpected mapping count';
    END IF;

    IF (SELECT count(*)
        FROM pricematch.canonical_listing_audit) <> 105
    THEN
        RAISE EXCEPTION 'Unexpected audit count';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pricematch.canonical_listing_audit a
        JOIN pricematch.listings l
          ON l.id = a.listing_id
        LEFT JOIN pricematch.product_canonical_map m
          ON m.original_product_id = a.original_product_id
        WHERE l.product_id IS DISTINCT FROM
            COALESCE(
                m.canonical_product_id,
                a.original_product_id
            )
    ) THEN
        RAISE EXCEPTION 'Incorrect listing assignment';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pricematch.product_canonical_map a
        JOIN pricematch.product_canonical_map b
          ON a.canonical_product_id = b.original_product_id
    ) THEN
        RAISE EXCEPTION 'Chained canonical mapping';
    END IF;
END $$;

SELECT
    count(*) AS integrated_groups
FROM (
    SELECT l.product_id
    FROM pricematch.listings l
    JOIN canonical_groups g
      ON g.canonical_product_id = l.product_id
    GROUP BY l.product_id
    HAVING count(DISTINCT l.source_id) >= 2
) AS verified;

SELECT
    (SELECT count(*) FROM pricematch.products)
        AS stored_products,
    (SELECT count(*) FROM pricematch.v_canonical_products)
        AS visible_products,
    (SELECT count(*) FROM pricematch.listings)
        AS listings,
    (SELECT count(*) FROM pricematch.match_reviews)
        AS reviews,
    (SELECT count(*) FROM pricematch.matching_predictions)
        AS predictions;
