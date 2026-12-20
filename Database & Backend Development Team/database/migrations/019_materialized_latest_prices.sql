CREATE MATERIALIZED VIEW pricematch.mv_combined_latest_prices AS
SELECT *
FROM pricematch.v_combined_latest_prices
WITH DATA;

CREATE UNIQUE INDEX mv_latest_prices_listing_uidx
ON pricematch.mv_combined_latest_prices (listing_id);

CREATE INDEX mv_latest_prices_product_idx
ON pricematch.mv_combined_latest_prices (product_id);

CREATE INDEX mv_latest_prices_retailer_idx
ON pricematch.mv_combined_latest_prices (retailer_id);

CREATE INDEX mv_latest_prices_product_price_idx
ON pricematch.mv_combined_latest_prices
(product_id, latest_price);

GRANT SELECT
ON pricematch.mv_combined_latest_prices
TO pricematch_backend;

ANALYZE pricematch.mv_combined_latest_prices;
