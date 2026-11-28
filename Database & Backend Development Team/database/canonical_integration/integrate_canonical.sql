CREATE TEMP TABLE canonical_groups AS
SELECT
    model_code,
    min(product_id) AS canonical_product_id,
    count(*) AS member_count
FROM candidates
GROUP BY model_code;

CREATE TEMP TABLE canonical_plan AS
SELECT
    c.model_code,
    c.product_id AS original_product_id,
    g.canonical_product_id
FROM candidates c
JOIN canonical_groups g USING (model_code)
WHERE c.product_id <> g.canonical_product_id;

DO $$
BEGIN
    IF (SELECT count(*) FROM candidates) <> 105
       OR (SELECT count(*) FROM canonical_groups) <> 49
       OR (SELECT count(*) FROM canonical_plan) <> 56
    THEN
        RAISE EXCEPTION 'Unexpected candidate counts';
    END IF;

    IF EXISTS (
        SELECT product_id
        FROM candidates
        GROUP BY product_id
        HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION 'Overlapping canonical groups';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pricematch.categories
        WHERE id = 157
          AND slug = 'smartphones'
          AND parent_id = 121
    ) THEN
        RAISE EXCEPTION 'Smartphone category mismatch';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM candidates c
        JOIN pricematch.products p
          ON p.id = c.product_id
        WHERE p.category_id IS NULL
           OR p.category_id NOT IN (121,157)
           OR p.category_code IS DISTINCT FROM '08'
    ) THEN
        RAISE EXCEPTION 'Unexpected product category';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM candidates c
        JOIN pricematch.listings l
          ON l.product_id = c.product_id
        LEFT JOIN pricematch.listing_specs s
          ON s.listing_id = l.id
        WHERE upper(trim(s.model_code))
                  IS DISTINCT FROM c.model_code
           OR lower(trim(s.brand))
                  IS DISTINCT FROM 'apple'
           OR s.storage_gb IS NULL
           OR nullif(trim(s.color_group),'') IS NULL
           OR s.quality_status IS DISTINCT FROM 'ok'
           OR l.item_condition IS DISTINCT FROM 'new'
    ) THEN
        RAISE EXCEPTION 'Incomplete or incompatible listing';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM candidates c
        JOIN pricematch.favorites f
          ON f.product_id = c.product_id
    ) OR EXISTS (
        SELECT 1
        FROM candidates c
        JOIN pricematch.price_alerts a
          ON a.product_id = c.product_id
    ) THEN
        RAISE EXCEPTION 'User dependencies require migration';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pricematch.comparison_pairs cp
        JOIN pricematch.listings a
          ON a.id = cp.listing_a_id
        JOIN pricematch.listings b
          ON b.id = cp.listing_b_id
        JOIN candidates ca
          ON ca.product_id = a.product_id
        JOIN candidates cb
          ON cb.product_id = b.product_id
         AND cb.model_code = ca.model_code
        WHERE cp.manual_label IN
            ('different','comparable','unsure')
    ) THEN
        RAISE EXCEPTION 'Conflicting manual evidence';
    END IF;
END $$;

CREATE TEMP TABLE before_counts AS
SELECT
    (SELECT count(*) FROM pricematch.products) AS products,
    (SELECT count(*) FROM pricematch.listings) AS listings,
    (SELECT count(*) FROM pricematch.listing_specs) AS specs,
    (SELECT count(*) FROM pricematch.sample_prices) AS prices,
    (SELECT count(*) FROM pricematch.matching_predictions)
        AS predictions,
    (SELECT count(*) FROM pricematch.match_reviews) AS reviews,
    (SELECT count(*) FROM pricematch.comparison_pairs) AS pairs;

INSERT INTO pricematch.product_canonical_map (
    original_product_id,
    canonical_product_id,
    matching_run_id,
    identity_key,
    method,
    original_category_id
)
SELECT
    cp.original_product_id,
    cp.canonical_product_id,
    14,
    cp.model_code,
    'exact_manufacturer_code',
    p.category_id
FROM canonical_plan cp
JOIN pricematch.products p
    ON p.id = cp.original_product_id;

UPDATE pricematch.listings l
SET product_id = cp.canonical_product_id
FROM canonical_plan cp
WHERE l.product_id = cp.original_product_id;

UPDATE pricematch.products p
SET category_id = 157,
    category_code = '08',
    updated_at = now()
FROM canonical_groups g
WHERE p.id = g.canonical_product_id;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM before_counts b
        WHERE b.products <>
            (SELECT count(*) FROM pricematch.products)
        OR b.listings <>
            (SELECT count(*) FROM pricematch.listings)
        OR b.specs <>
            (SELECT count(*) FROM pricematch.listing_specs)
        OR b.prices <>
            (SELECT count(*) FROM pricematch.sample_prices)
        OR b.predictions <>
            (SELECT count(*) FROM pricematch.matching_predictions)
        OR b.reviews <>
            (SELECT count(*) FROM pricematch.match_reviews)
        OR b.pairs <>
            (SELECT count(*) FROM pricematch.comparison_pairs)
    ) THEN
        RAISE EXCEPTION 'Unexpected record count change';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pricematch.listings l
        JOIN canonical_plan cp
          ON cp.original_product_id = l.product_id
    ) THEN
        RAISE EXCEPTION 'Listings remain on superseded products';
    END IF;
END $$;

SELECT * FROM before_counts;

SELECT
    (SELECT count(*) FROM pricematch.products)
        AS stored_products,
    (SELECT count(*) FROM pricematch.v_canonical_products)
        AS visible_products,
    (SELECT count(*) FROM pricematch.product_canonical_map)
        AS mapped_products,
    (SELECT count(*) FROM pricematch.listings)
        AS listings;

SELECT
    g.model_code,
    g.canonical_product_id,
    count(DISTINCT l.id) AS listings,
    count(DISTINCT l.source_id) AS sources
FROM canonical_groups g
JOIN pricematch.listings l
    ON l.product_id = g.canonical_product_id
GROUP BY g.model_code, g.canonical_product_id
ORDER BY g.model_code;
