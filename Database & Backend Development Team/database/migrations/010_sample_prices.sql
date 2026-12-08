CREATE TABLE pricematch.sample_prices (
    listing_id bigint NOT NULL
        REFERENCES pricematch.listings(id)
        ON DELETE CASCADE,
    price_date date NOT NULL,
    price numeric(12,2) NOT NULL
        CHECK (price > 0),
    currency char(3) NOT NULL
        CHECK (currency ~ '^[A-Z]{3}$'),
    source_file text NOT NULL,
    source_record jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(source_record) = 'object'),
    imported_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (listing_id, price_date)
);

CREATE INDEX sample_prices_date_idx
ON pricematch.sample_prices(price_date);

CREATE VIEW pricematch.v_combined_price_history AS
SELECT
    h.listing_id,
    h.product_id,
    h.raw_product_id,
    h.category,
    h.price_date,
    h.price,
    h.currency,
    'shared_inflation'::text AS price_source
FROM pricematch.v_price_history h

UNION ALL

SELECT
    l.id,
    l.product_id,
    l.raw_product_id,
    NULL::char(2),
    s.price_date,
    s.price,
    s.currency,
    'recorded_sample'::text
FROM pricematch.sample_prices s
JOIN pricematch.listings l
    ON l.id = s.listing_id
WHERE NOT EXISTS (
    SELECT 1
    FROM pricematch.v_price_history h
    WHERE h.listing_id = s.listing_id
      AND h.price_date = s.price_date
);

CREATE VIEW pricematch.v_combined_latest_prices AS
SELECT
    l.*,
    p.price AS latest_price,
    p.price_date,
    CURRENT_DATE - p.price_date AS price_age_days,
    p.price_source
FROM pricematch.v_listings l
LEFT JOIN LATERAL (
    SELECT
        h.price,
        h.price_date,
        h.price_source
    FROM pricematch.v_combined_price_history h
    WHERE h.listing_id = l.listing_id
    ORDER BY h.price_date DESC
    LIMIT 1
) p ON true;
