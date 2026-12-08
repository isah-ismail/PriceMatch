BEGIN ISOLATION LEVEL REPEATABLE READ;
SET LOCAL lock_timeout='10s';
SET LOCAL statement_timeout='30s';
\timing on
CREATE VIEW pricematch.v_inflation_category_map AS
SELECT
    c.code AS coicop_code,
    m.category_id,
    m.matched_prefix
FROM public.coicop c
JOIN LATERAL (
    SELECT
        cm.category_id,
        cm.coicop_code AS matched_prefix
    FROM pricematch.category_mappings cm
    WHERE cm.source_id IS NULL
      AND cm.retailer_category IS NULL
      AND cm.coicop_code IS NOT NULL
      AND c.code LIKE cm.coicop_code || '%'
    ORDER BY length(cm.coicop_code) DESC
    LIMIT 1
) m ON true
WHERE NOT EXISTS (
    SELECT 1
    FROM pricematch.category_mappings cm
    WHERE cm.source_id IS NULL
      AND cm.retailer_category IS NULL
      AND cm.coicop_code=m.matched_prefix
      AND cm.category_id<>m.category_id
);


CREATE VIEW pricematch.v_inflation_classified_catalog AS
SELECT
    r.*,
    m.category_id,
    c.name AS category_name,
    c.slug AS category_slug,
    m.matched_prefix,
    CASE
        WHEN m.category_id IS NOT NULL
            THEN 'coicop_mapped'
        WHEN r.coicop_code IS NULL
            THEN 'missing_coicop'
        ELSE 'unmapped_coicop'
    END AS classification_status
FROM pricematch.v_inflation_catalog r
LEFT JOIN pricematch.v_inflation_category_map m
    ON m.coicop_code=r.coicop_code
LEFT JOIN pricematch.categories c
    ON c.id=m.category_id;


CREATE VIEW pricematch.v_inflation_category_summary AS
SELECT
    raw_category,
    category_id,
    category_name,
    category_slug,
    classification_status,
    count(*) AS records,
    count(*) FILTER (
        WHERE integration_status='core_linked'
    ) AS linked_records,
    count(*) FILTER (
        WHERE integration_status='raw_only'
    ) AS raw_only_records
FROM pricematch.v_inflation_classified_catalog
GROUP BY
    raw_category,
    category_id,
    category_name,
    category_slug,
    classification_status;
DO $$
DECLARE
    original_count bigint;
    classified_count bigint;
BEGIN
    SELECT count(*) INTO original_count
    FROM pricematch.v_inflation_catalog;

    SELECT count(*) INTO classified_count
    FROM pricematch.v_inflation_classified_catalog;

    IF original_count<>classified_count THEN
        RAISE EXCEPTION 'Classification changed catalog cardinality';
    END IF;

    RAISE NOTICE 'Original records: %',original_count;
    RAISE NOTICE 'Classification records: %',classified_count;
END $$;

SELECT
    classification_status,
    count(*) AS records
FROM pricematch.v_inflation_classified_catalog
GROUP BY classification_status;

SELECT
    raw_category,
    category_name,
    classification_status,
    records
FROM pricematch.v_inflation_category_summary
ORDER BY records DESC
LIMIT 30;

SELECT
    raw_product_id,
    product_name,
    raw_category,
    coicop_code,
    category_name,
    classification_status
FROM pricematch.v_inflation_classified_catalog
WHERE raw_category='01'
  AND coicop_code IS NOT NULL
  AND left(coicop_code,2)<>'01'
ORDER BY raw_product_id
LIMIT 15;
ROLLBACK;
