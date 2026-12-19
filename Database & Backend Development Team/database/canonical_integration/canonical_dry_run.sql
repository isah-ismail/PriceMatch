BEGIN ISOLATION LEVEL REPEATABLE READ;

SET LOCAL lock_timeout = '15s';
SET LOCAL statement_timeout = '300s';

LOCK TABLE
    pricematch.products,
    pricematch.listings,
    pricematch.listing_specs,
    pricematch.favorites,
    pricematch.price_alerts,
    pricematch.match_reviews,
    pricematch.matching_predictions,
    pricematch.comparison_pairs
IN SHARE ROW EXCLUSIVE MODE;
CREATE TABLE pricematch.product_canonical_map (
    original_product_id bigint PRIMARY KEY
        REFERENCES pricematch.products(id)
        ON DELETE RESTRICT,

    canonical_product_id bigint NOT NULL
        REFERENCES pricematch.products(id)
        ON DELETE RESTRICT,

    matching_run_id bigint NOT NULL
        REFERENCES pricematch.matching_runs(id)
        ON DELETE RESTRICT,

    identity_key text NOT NULL,
    method text NOT NULL,
    original_category_id bigint
        REFERENCES pricematch.categories(id),

    created_at timestamptz NOT NULL DEFAULT now(),

    CHECK (original_product_id <> canonical_product_id),
    CHECK (length(trim(identity_key)) > 0)
);

CREATE INDEX idx_canonical_map_target
ON pricematch.product_canonical_map(canonical_product_id);

CREATE VIEW pricematch.v_canonical_products AS
SELECT p.*
FROM pricematch.products p
WHERE NOT EXISTS (
    SELECT 1
    FROM pricematch.product_canonical_map m
    WHERE m.original_product_id = p.id
);
CREATE TEMP TABLE candidates AS
WITH pairs AS (
    SELECT
        m.id AS prediction_id,
        upper(trim(sa.model_code)) AS model_code,
        a.product_id AS product_a,
        b.product_id AS product_b
    FROM pricematch.matching_predictions m
    JOIN pricematch.listings a ON a.id=m.listing_a_id
    JOIN pricematch.listings b ON b.id=m.listing_b_id
    JOIN pricematch.listing_specs sa ON sa.listing_id=a.id
    JOIN pricematch.listing_specs sb ON sb.listing_id=b.id
    WHERE m.run_id=14
      AND m.decision='same'
      AND m.id<>1369
      AND a.product_id IS NOT NULL
      AND b.product_id IS NOT NULL
      AND nullif(trim(sa.model_code),'') IS NOT NULL
      AND upper(trim(sa.model_code))=
          upper(trim(sb.model_code))
),
members AS (
    SELECT model_code, product_a AS product_id FROM pairs
    UNION
    SELECT model_code, product_b FROM pairs
)
SELECT model_code, product_id
FROM members
;
CREATE TABLE pricematch.canonical_listing_audit (
    listing_id bigint PRIMARY KEY
        REFERENCES pricematch.listings(id),
    original_product_id bigint NOT NULL
        REFERENCES pricematch.products(id),
    original_category_id bigint
        REFERENCES pricematch.categories(id),
    matching_run_id bigint NOT NULL
        REFERENCES pricematch.matching_runs(id),
    original_product_updated_at timestamptz NOT NULL,
    original_listing_specs jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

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
CREATE TEMP TABLE phone_metadata_repairs (
    listing_id bigint PRIMARY KEY,
    model_code text NOT NULL,
    storage_gb numeric,
    color_group text
);

INSERT INTO phone_metadata_repairs VALUES
(45001, 'MG6J4TU/A', 256, NULL),
(45000, 'MG6L4TU/A', NULL, 'Sis Mavisi'),
(44999, 'MG6M4TU/A', NULL, 'Lavanta'),
(44997, 'MG6N4TU/A', NULL, 'Ada Çayı'),
(45057, 'MJXN4TU/A', 256, 'Siyah'),
(45065, 'MJXT4TU/A', 512, 'Siyah'),
(45064, 'MJXU4TU/A', 512, 'Gümüş'),
(45053, 'MJXX4TU/A', 1024, 'Siyah'),
(45052, 'MJXY4TU/A', 1024, 'Gümüş');

DO $$
BEGIN
    IF (
        SELECT count(*)
        FROM phone_metadata_repairs r
        JOIN pricematch.listing_specs s
          ON s.listing_id = r.listing_id
        JOIN pricematch.listings l
          ON l.id = r.listing_id
        WHERE upper(trim(s.model_code)) = r.model_code
          AND strpos(l.title, r.model_code) > 0
          AND (
              r.color_group IS NULL
              OR strpos(l.title, r.color_group) > 0
          )
          AND (
              r.storage_gb IS NULL
              OR (
                  r.storage_gb = 1024
                  AND l.title LIKE '%1TB%'
              )
              OR (
                  r.storage_gb <> 1024
                  AND strpos(
                      l.title,
                      r.storage_gb::text || 'GB'
                  ) > 0
              )
          )
    ) <> 9 THEN
        RAISE EXCEPTION 'Metadata repair validation failed';
    END IF;
END $$;

UPDATE pricematch.listing_specs s
SET
    storage_gb = COALESCE(s.storage_gb, r.storage_gb),
    color_group = COALESCE(
        nullif(trim(s.color_group),''),
        r.color_group
    ),
    attributes = s.attributes || jsonb_build_object(
        'metadata_repair_source', 'listing_title',
        'metadata_repair_model', r.model_code
    ),
    updated_at = now()
FROM phone_metadata_repairs r
WHERE s.listing_id = r.listing_id;

SELECT
    s.listing_id,
    s.model_code,
    s.storage_gb,
    s.color_group
FROM pricematch.listing_specs s
JOIN phone_metadata_repairs r
    ON r.listing_id = s.listing_id
ORDER BY s.listing_id;
UPDATE pricematch.listing_specs s
SET
    color = COALESCE(
        nullif(trim(s.color),''),
        v.specific_color
    ),
    color_group = v.normalized_color,
    attributes = s.attributes || jsonb_build_object(
        'color_normalization_source',
        'existing_catalog_convention'
    ),
    updated_at = now()
FROM (
    VALUES
        (45000, 'MG6L4TU/A', 'Sis Mavisi', 'Mavi'),
        (44999, 'MG6M4TU/A', 'Lavanta', 'Mor'),
        (44997, 'MG6N4TU/A', 'Ada Çayı', 'Yeşil')
) AS v(
    listing_id,
    model_code,
    specific_color,
    normalized_color
)
WHERE s.listing_id = v.listing_id
  AND s.model_code = v.model_code
  AND s.color_group = v.specific_color;

SELECT
    listing_id,
    model_code,
    color,
    color_group
FROM pricematch.listing_specs
WHERE listing_id IN (45000,44999,44997);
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
ROLLBACK;
