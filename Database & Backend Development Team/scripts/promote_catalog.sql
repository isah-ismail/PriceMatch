\set ON_ERROR_STOP on

BEGIN ISOLATION LEVEL REPEATABLE READ;

SET LOCAL lock_timeout = '15s';
SET LOCAL statement_timeout = '300s';

LOCK TABLE pricematch.products,
           pricematch.listings,
           pricematch.listing_specs
IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE promotion_candidates
ON COMMIT DROP AS
SELECT
    c.id AS staging_id,
    c.retailer_id,
    c.dataset_version,
    c.source_file,
    c.record_key,
    c.retailer_product_id,
    c.original_name,
    c.standardized_name,
    c.source_record,
    r.id AS raw_id,
    r.source_id,
    r.category AS raw_category,
    r.first_seen,
    r.last_seen,
    r.pack_qty,
    r.pack_unit,
    COALESCE(
        NULLIF(BTRIM(r.coicop_code), ''),
        NULLIF(BTRIM(c.coicop_code), '')
    ) AS effective_code
FROM pricematch.catalog_staging c
JOIN public.raw_products r
    ON r.id = c.candidate_raw_product_id
   AND r.source_id = c.candidate_source_id
   AND r.product_name = c.original_name
JOIN public.sources s
    ON s.id = r.source_id
   AND s.retailer_id = c.retailer_id
JOIN public.retailers rt
    ON rt.id = s.retailer_id
WHERE c.linkage_status = 'eligible_candidate'
  AND c.quality_status = 'clean'
  AND r.category::text =
      LPAD((r.id / 10000000000)::text, 2, '0')
  AND (
      NULLIF(BTRIM(c.coicop_code), '') IS NULL
      OR NULLIF(BTRIM(r.coicop_code), '') IS NULL
      OR BTRIM(c.coicop_code) = BTRIM(r.coicop_code)
  )
  AND NOT EXISTS (
      SELECT 1
      FROM public.raw_products other
      WHERE other.source_id = r.source_id
        AND other.product_name = r.product_name
        AND other.id <> r.id
  );

ALTER TABLE promotion_candidates
ADD PRIMARY KEY (raw_id);

DO $$
BEGIN
    IF (SELECT COUNT(*) FROM promotion_candidates)
       <>
       (SELECT COUNT(*)
        FROM pricematch.catalog_staging
        WHERE linkage_status = 'eligible_candidate')
    THEN
        RAISE EXCEPTION
            'Candidate revalidation failed';
    END IF;
END $$;

ALTER TABLE promotion_candidates
ADD COLUMN mapped_category_id bigint;

UPDATE promotion_candidates p
SET mapped_category_id = (
    SELECT CASE
        WHEN COUNT(DISTINCT m.category_id) = 1
        THEN MIN(m.category_id)
        ELSE NULL
    END
    FROM pricematch.category_mappings m
    WHERE m.source_id IS NULL
      AND m.retailer_category IS NULL
      AND p.effective_code LIKE m.coicop_code || '%'
      AND LENGTH(m.coicop_code) = (
          SELECT MAX(LENGTH(m2.coicop_code))
          FROM pricematch.category_mappings m2
          WHERE m2.source_id IS NULL
            AND m2.retailer_category IS NULL
            AND p.effective_code LIKE
                m2.coicop_code || '%'
      )
)
WHERE EXISTS (
    SELECT 1
    FROM public.coicop co
    WHERE co.code = p.effective_code
);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM promotion_candidates p
        JOIN pricematch.listings l
          ON l.raw_product_id = p.raw_id
          OR (
              l.source_id = p.source_id
              AND l.listing_key =
                  'raw:' || p.raw_id::text
          )
        LEFT JOIN pricematch.listing_specs ls
          ON ls.listing_id = l.id
        WHERE l.raw_product_id IS DISTINCT FROM p.raw_id
           OR l.source_id IS DISTINCT FROM p.source_id
           OR l.listing_key IS DISTINCT FROM
              ('raw:' || p.raw_id::text)
           OR l.product_id IS NULL
           OR ls.attributes->>'promotion_staging_id'
              IS DISTINCT FROM p.staging_id::text
    ) THEN
        RAISE EXCEPTION
            'Existing listing identity conflict';
    END IF;
END $$;

CREATE TEMP TABLE promotion_new
ON COMMIT DROP AS
SELECT p.*
FROM promotion_candidates p
WHERE NOT EXISTS (
    SELECT 1
    FROM pricematch.listings l
    WHERE l.raw_product_id = p.raw_id
);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM promotion_new p
        JOIN pricematch.listings l
          ON l.source_id = p.source_id
         AND l.retailer_product_id =
             p.retailer_product_id
        WHERE p.retailer_product_id IS NOT NULL
    ) THEN
        RAISE EXCEPTION
            'Existing retailer product overlap';
    END IF;
END $$;

CREATE TEMP TABLE promotion_counts
ON COMMIT DROP AS
SELECT
    (SELECT COUNT(*) FROM pricematch.products)
        AS products_before,
    (SELECT COUNT(*) FROM pricematch.listings)
        AS listings_before,
    (SELECT COUNT(*) FROM pricematch.listing_specs)
        AS specs_before,
    (SELECT COUNT(*) FROM promotion_new)
        AS expected_new;

WITH inserted_products AS (
    INSERT INTO pricematch.products (
        name,
        brand,
        model,
        variant,
        category_code,
        category_id,
        specifications,
        image_url
    )
    SELECT
        COALESCE(
            NULLIF(BTRIM(standardized_name), ''),
            original_name
        ),
        NULLIF(BTRIM(source_record->>'brand'), ''),
        NULLIF(BTRIM(source_record->>'model'), ''),
        NULLIF(BTRIM(source_record->>'variant'), ''),
        CASE
            WHEN mapped_category_id IS NOT NULL
            THEN LEFT(effective_code, 2)
            ELSE NULL
        END,
        mapped_category_id,
        jsonb_build_object(
            'promotion_staging_id', staging_id,
            'raw_product_id', raw_id,
            'identity_status', 'provisional',
            'coicop_code', effective_code,
            'pack_quantity', pack_qty,
            'pack_unit', pack_unit,
            'barcode',
                NULLIF(source_record->>'barcode', ''),
            'size',
                NULLIF(source_record->>'size', '')
        ),
        NULLIF(BTRIM(source_record->>'image_url'), '')
    FROM promotion_new
    RETURNING id, specifications
),
inserted_listings AS (
    INSERT INTO pricematch.listings (
        product_id,
        source_id,
        raw_product_id,
        listing_key,
        retailer_product_id,
        title,
        product_url,
        image_url,
        item_condition,
        currency,
        first_seen_date,
        last_seen_date
    )
    SELECT
        ip.id,
        p.source_id,
        p.raw_id,
        'raw:' || p.raw_id::text,
        p.retailer_product_id,
        p.original_name,
        NULLIF(BTRIM(p.source_record->>'product_url'), ''),
        NULLIF(BTRIM(p.source_record->>'image_url'), ''),
        CASE
            WHEN LOWER(p.source_record->>'condition')
                 IN ('new', 'used', 'display',
                     'refurbished', 'unknown')
            THEN LOWER(p.source_record->>'condition')
            ELSE 'unknown'
        END,
        'TRY',
        p.first_seen,
        p.last_seen
    FROM promotion_new p
    JOIN inserted_products ip
      ON (ip.specifications->>'raw_product_id')::bigint
         = p.raw_id
    RETURNING id, raw_product_id
)
INSERT INTO pricematch.listing_specs (
    listing_id,
    brand,
    model_code,
    retailer_category,
    color,
    capacity,
    is_bundle,
    quality_status,
    quality_reason,
    attributes,
    source_record
)
SELECT
    l.id,
    NULLIF(BTRIM(p.source_record->>'brand'), ''),
    NULLIF(BTRIM(p.source_record->>'model'), ''),
    NULLIF(BTRIM(p.source_record->>'store_category'), ''),
    NULLIF(BTRIM(p.source_record->>'color'), ''),
    NULLIF(BTRIM(p.source_record->>'capacity'), ''),
    CASE LOWER(p.source_record->>'is_bundle')
        WHEN 'true' THEN TRUE
        WHEN 'false' THEN FALSE
        ELSE NULL
    END,
    'ok',
    NULLIF(BTRIM(p.source_record->>'review_reason'), ''),
    jsonb_build_object(
        'promotion_staging_id', p.staging_id,
        'dataset_version', p.dataset_version,
        'source_file', p.source_file,
        'record_key', p.record_key,
        'coicop_code', p.effective_code,
        'pack_quantity', p.pack_qty,
        'pack_unit', p.pack_unit,
        'barcode',
            NULLIF(p.source_record->>'barcode', ''),
        'size',
            NULLIF(p.source_record->>'size', ''),
        'variant',
            NULLIF(p.source_record->>'variant', '')
    ),
    p.source_record
FROM inserted_listings l
JOIN promotion_new p
    ON p.raw_id = l.raw_product_id;

DO $$
DECLARE
    expected bigint;
    pb bigint;
    lb bigint;
    sb bigint;
BEGIN
    SELECT expected_new,
           products_before,
           listings_before,
           specs_before
    INTO expected, pb, lb, sb
    FROM promotion_counts;

    IF (SELECT COUNT(*) FROM pricematch.products)
        <> pb + expected
       OR
       (SELECT COUNT(*) FROM pricematch.listings)
        <> lb + expected
       OR
       (SELECT COUNT(*) FROM pricematch.listing_specs)
        <> sb + expected
    THEN
        RAISE EXCEPTION
            'Post-import count validation failed';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM promotion_candidates p
        LEFT JOIN pricematch.listings l
            ON l.raw_product_id = p.raw_id
        LEFT JOIN pricematch.products pr
            ON pr.id = l.product_id
        LEFT JOIN pricematch.listing_specs ls
            ON ls.listing_id = l.id
        WHERE l.id IS NULL
           OR pr.id IS NULL
           OR ls.listing_id IS NULL
    ) THEN
        RAISE EXCEPTION
            'Incomplete product/listing/specification';
    END IF;
END $$;

SELECT
    retailer_id,
    COUNT(*) AS integrated_candidates,
    COUNT(mapped_category_id) AS classified,
    COUNT(*) FILTER (
        WHERE mapped_category_id IS NULL
    ) AS unclassified
FROM promotion_candidates
GROUP BY retailer_id
ORDER BY retailer_id;

SELECT * FROM promotion_counts;

SELECT
    (SELECT COUNT(*) FROM pricematch.products)
        AS total_products,
    (SELECT COUNT(*) FROM pricematch.listings)
        AS total_listings,
    (SELECT COUNT(*) FROM pricematch.listing_specs)
        AS total_specs;

\if :commit
    COMMIT;
    \echo PROMOTION COMMITTED SUCCESSFULLY
\else
    ROLLBACK;
    \echo DRY RUN SUCCESSFUL - CHANGES ROLLED BACK
\endif
