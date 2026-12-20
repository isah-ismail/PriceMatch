CREATE TEMP TABLE financial_service_keys AS
SELECT
    lower(trim(retailer_id)) AS retailer_key,
    lower(trim(original_name)) AS name_key,
    min(service_id) AS service_id
FROM pricematch.v_financial_services
GROUP BY 1,2
HAVING count(*)=1;

CREATE UNIQUE INDEX
ON financial_service_keys(retailer_key,name_key);

ANALYZE financial_service_keys;

INSERT INTO pricematch.financial_comparison_links (
    comparison_id,
    service_a_id,
    service_b_id
)
SELECT
    m.id,
    a.service_id,
    b.service_id
FROM pricematch.service_comparison_staging m
JOIN financial_service_keys a
    ON a.retailer_key=lower(trim(m.retailer_a))
   AND a.name_key=lower(trim(m.product_a))
JOIN financial_service_keys b
    ON b.retailer_key=lower(trim(m.retailer_b))
   AND b.name_key=lower(trim(m.product_b));

ANALYZE pricematch.financial_comparison_links;

DO $$
BEGIN
    IF (
        SELECT count(*)
        FROM pricematch.financial_comparison_links
    ) <> 52232 THEN
        RAISE EXCEPTION 'Incomplete financial comparison links';
    END IF;
END $$;

SELECT count(*) AS stored_comparison_links
FROM pricematch.financial_comparison_links;
