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
