CREATE OR REPLACE VIEW pricematch.v_combined_latest_prices AS
SELECT
    l.*,
    p.price AS latest_price,
    p.price_date,
    CURRENT_DATE - p.price_date AS price_age_days,
    p.price_source
FROM pricematch.v_listings l
LEFT JOIN LATERAL (
    SELECT candidate.price,
           candidate.price_date,
           candidate.price_source
    FROM (
        (
            SELECT rp.price,
                   rp.price_date,
                   'shared_inflation'::text AS price_source,
                   1 AS priority
            FROM public.raw_prices rp
            WHERE rp.raw_product_id = l.raw_product_id
              AND rp.category = l.raw_category
            ORDER BY rp.price_date DESC
            LIMIT 1
        )
        UNION ALL
        (
            SELECT sp.price,
                   sp.price_date,
                   'recorded_sample'::text AS price_source,
                   2 AS priority
            FROM pricematch.sample_prices sp
            WHERE sp.listing_id = l.listing_id
            ORDER BY sp.price_date DESC
            LIMIT 1
        )
    ) candidate
    ORDER BY candidate.price_date DESC,
             candidate.priority
    LIMIT 1
) p ON true;
