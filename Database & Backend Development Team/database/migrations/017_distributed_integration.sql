CREATE OR REPLACE VIEW pricematch.v_inflation_catalog AS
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
FROM public.all_raw_products r
LEFT JOIN public.all_sources s
    ON s.id = r.source_id
    AND s.server = r.server
LEFT JOIN public.retailers rt
    ON rt.id = s.retailer_id
LEFT JOIN pricematch.listings l
    ON l.raw_product_id = r.id
    AND l.source_id = r.source_id
LEFT JOIN public.all_product_matches pm
    ON pm.raw_product_id = r.id;

CREATE OR REPLACE VIEW pricematch.v_inflation_price_history AS
SELECT
    raw_product_id,
    category AS raw_category,
    price_date,
    price
FROM public.all_raw_prices;

CREATE OR REPLACE FUNCTION pricematch.get_inflation_latest_price(
    p_raw_product_id bigint,
    p_category character(2)
)
RETURNS TABLE(
    raw_product_id bigint,
    raw_category character(2),
    price numeric,
    price_date date
)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $function$
    SELECT p.raw_product_id,
           p.raw_category,
           p.price,
           p.price_date
    FROM pricematch.v_inflation_price_history p
    WHERE p.raw_product_id = p_raw_product_id
      AND p.raw_category = p_category
      AND p.price_date <= CURRENT_DATE
    ORDER BY p.price_date DESC
    LIMIT 1;
$function$;
