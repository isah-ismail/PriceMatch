CREATE VIEW pricematch.v_listings AS
SELECT
    l.id AS listing_id,
    l.product_id,
    l.listing_key,
    l.retailer_product_id,
    l.raw_product_id,
    l.source_id,
    s.retailer_id,
    COALESCE(r.name, s.name, l.source_id) AS retailer_name,
    r.website AS retailer_website,
    rp.category AS raw_category,
    rp.coicop_code,
    l.title,
    l.product_url,
    l.image_url,
    l.item_condition,
    l.currency,
    l.in_stock,
    l.availability_checked_at,
    l.last_seen_at,
    ls.brand,
    ls.model_code,
    ls.family,
    ls.retailer_category,
    ls.color,
    ls.color_group,
    ls.storage_gb,
    ls.ram_gb,
    ls.screen_size_in,
    ls.capacity,
    ls.processor,
    ls.connectivity,
    ls.description,
    ls.is_bundle,
    ls.quality_status,
    ls.quality_reason,
    ls.attributes
FROM pricematch.listings l
LEFT JOIN public.raw_products rp
    ON rp.id = l.raw_product_id
    AND rp.source_id = l.source_id
    AND rp.category =
        lpad((l.raw_product_id / 10000000000)::text, 2, '0')
LEFT JOIN public.sources s
    ON s.id = l.source_id
LEFT JOIN public.retailers r
    ON r.id = s.retailer_id
LEFT JOIN pricematch.listing_specs ls
    ON ls.listing_id = l.id;

CREATE VIEW pricematch.v_price_history AS
SELECT
    l.id AS listing_id,
    l.product_id,
    l.raw_product_id,
    rp.category,
    p.price_date,
    p.price,
    l.currency
FROM pricematch.listings l
JOIN public.raw_products rp
    ON rp.id = l.raw_product_id
    AND rp.source_id = l.source_id
    AND rp.category =
        lpad((l.raw_product_id / 10000000000)::text, 2, '0')
JOIN public.raw_prices p
    ON p.raw_product_id = rp.id
    AND p.category = rp.category;

CREATE VIEW pricematch.v_latest_prices AS
SELECT
    l.*,
    p.price AS latest_price,
    p.price_date,
    CURRENT_DATE - p.price_date AS price_age_days
FROM pricematch.v_listings l
LEFT JOIN LATERAL (
    SELECT price, price_date
    FROM public.raw_prices
    WHERE raw_product_id = l.raw_product_id
      AND category = l.raw_category
    ORDER BY price_date DESC
    LIMIT 1
) p ON true;

CREATE VIEW pricematch.v_category_descendants AS
WITH RECURSIVE hierarchy AS (
    SELECT
        id AS ancestor_id,
        id AS descendant_id,
        0 AS depth,
        ARRAY[id] AS path
    FROM pricematch.categories

    UNION ALL

    SELECT
        h.ancestor_id,
        c.id,
        h.depth + 1,
        h.path || c.id
    FROM hierarchy h
    JOIN pricematch.categories c
        ON c.parent_id = h.descendant_id
    WHERE NOT c.id = ANY(h.path)
)
SELECT
    ancestor_id,
    descendant_id,
    depth
FROM hierarchy;
