GRANT USAGE ON SCHEMA pricematch
TO pricematch_backend;

GRANT SELECT ON
    pricematch.products,
    pricematch.listings,
    pricematch.listing_specs,
    pricematch.categories,
    pricematch.product_canonical_map,
    pricematch.favorites,
    pricematch.price_alerts,
    pricematch.alert_events,
    pricematch.v_listings,
    pricematch.v_canonical_products,
    pricematch.v_combined_latest_prices,
    pricematch.mv_combined_latest_prices,
    pricematch.v_combined_price_history,
    pricematch.v_category_descendants,
    pricematch.v_financial_services,
    pricematch.v_financial_latest_fees,
    pricematch.v_financial_fee_history,
    pricematch.v_financial_comparisons,
    pricematch.v_inflation_catalog,
    pricematch.v_inflation_classified_catalog,
    pricematch.v_inflation_price_history,
    pricematch.v_inflation_unlinked_catalog,
    pricematch.v_inflation_category_summary
TO pricematch_backend;

GRANT EXECUTE ON FUNCTION
    pricematch.get_inflation_latest_price(bigint, character)
TO pricematch_backend;
