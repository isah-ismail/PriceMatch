BEGIN ISOLATION LEVEL REPEATABLE READ;
SET LOCAL lock_timeout='10s';
SET LOCAL statement_timeout='30s';
\timing on
CREATE VIEW pricematch.v_inflation_catalog AS
SELECT
    r.id AS raw_product_id,
    r.category AS raw_category,
    r.source_id,
    s.retailer_id,
    rt.name AS retailer_name,
    r.product_name,
    r.product_key,
    r.variant_key,
    r.brand,
    r.pack_qty,
    r.pack_unit,
    r.coicop_code,
    r.category_number,
    r.sub_category_number,
    r.first_seen,
    r.last_seen,
    l.id AS listing_id,
    l.product_id,
    pm.catalog_item_id AS inflation_catalog_item_id,
    pm.method::text AS inflation_match_method,
    pm.confidence AS inflation_match_confidence,
    CASE
        WHEN l.id IS NOT NULL THEN 'core_linked'
        ELSE 'raw_only'
    END AS integration_status
FROM public.raw_products r
LEFT JOIN public.sources s
    ON s.id=r.source_id
LEFT JOIN public.retailers rt
    ON rt.id=s.retailer_id
LEFT JOIN pricematch.listings l
    ON l.raw_product_id=r.id
   AND l.source_id=r.source_id
LEFT JOIN public.product_matches pm
    ON pm.raw_product_id=r.id;


CREATE VIEW pricematch.v_inflation_unlinked_catalog AS
SELECT *
FROM pricematch.v_inflation_catalog
WHERE integration_status='raw_only';


CREATE VIEW pricematch.v_inflation_price_history AS
SELECT
    raw_product_id,
    category AS raw_category,
    price_date,
    price
FROM public.raw_prices;


CREATE VIEW pricematch.v_inflation_coverage AS
SELECT
    raw_category,
    source_id,
    retailer_id,
    retailer_name,
    count(*) AS raw_records,
    count(*) FILTER (
        WHERE integration_status='core_linked'
    ) AS linked_records,
    count(*) FILTER (
        WHERE integration_status='raw_only'
    ) AS unlinked_records,
    count(*) FILTER (
        WHERE coicop_code IS NOT NULL
    ) AS classified_records,
    count(*) FILTER (
        WHERE inflation_catalog_item_id IS NOT NULL
    ) AS inflation_matched_records,
    min(first_seen) AS earliest_seen,
    max(last_seen) AS latest_seen
FROM pricematch.v_inflation_catalog
GROUP BY
    raw_category,
    source_id,
    retailer_id,
    retailer_name;

CREATE FUNCTION pricematch.get_inflation_latest_price(
    p_raw_product_id bigint,
    p_category character(2)
)
RETURNS TABLE (
    raw_product_id bigint,
    raw_category character(2),
    price numeric,
    price_date date
)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $function$
    SELECT
        p.raw_product_id,
        p.category,
        p.price,
        p.price_date
    FROM public.raw_prices p
    WHERE p.raw_product_id=p_raw_product_id
      AND p.category=p_category
      AND p.price_date<=CURRENT_DATE
    ORDER BY p.price_date DESC
    LIMIT 1;
$function$;
DO $$
DECLARE
    raw_count bigint;
    catalog_count bigint;
    linked_count bigint;
    unlinked_count bigint;
BEGIN
    SELECT count(*) INTO raw_count
    FROM public.raw_products;

    SELECT
        count(*),
        count(*) FILTER (
            WHERE integration_status='core_linked'
        ),
        count(*) FILTER (
            WHERE integration_status='raw_only'
        )
    INTO catalog_count,linked_count,unlinked_count
    FROM pricematch.v_inflation_catalog;

    IF raw_count<>catalog_count THEN
        RAISE EXCEPTION 'Catalog coverage mismatch';
    END IF;

    IF linked_count+unlinked_count<>raw_count THEN
        RAISE EXCEPTION 'Integration status mismatch';
    END IF;

    RAISE NOTICE 'Raw records: %',raw_count;
    RAISE NOTICE 'Catalog records: %',catalog_count;
    RAISE NOTICE 'Linked records: %',linked_count;
    RAISE NOTICE 'Unlinked records: %',unlinked_count;
END $$;

SELECT
    raw_category,
    sum(raw_records) AS raw_records,
    sum(linked_records) AS linked_records,
    sum(unlinked_records) AS unlinked_records,
    sum(classified_records) AS classified_records,
    sum(inflation_matched_records) AS inflation_matches
FROM pricematch.v_inflation_coverage
GROUP BY raw_category
ORDER BY raw_category;

SELECT *
FROM pricematch.get_inflation_latest_price(
    10000000001,'01'
);

SELECT *
FROM pricematch.v_inflation_price_history
WHERE raw_product_id=10000000001
  AND raw_category='01'
  AND price_date>=CURRENT_DATE-30
ORDER BY price_date DESC
LIMIT 10;
ROLLBACK;
