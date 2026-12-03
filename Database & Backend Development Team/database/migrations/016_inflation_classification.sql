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
