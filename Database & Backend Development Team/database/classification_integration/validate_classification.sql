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
