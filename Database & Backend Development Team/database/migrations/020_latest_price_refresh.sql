CREATE OR REPLACE FUNCTION
    pricematch.refresh_latest_prices()
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $function$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY
        pricematch.mv_combined_latest_prices;

    ANALYZE pricematch.mv_combined_latest_prices;
END;
$function$;

REVOKE ALL ON FUNCTION
    pricematch.refresh_latest_prices()
FROM PUBLIC;

GRANT USAGE ON SCHEMA pricematch
TO alpdalli;

GRANT EXECUTE ON FUNCTION
    pricematch.refresh_latest_prices()
TO alpdalli;
