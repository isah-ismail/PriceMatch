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
