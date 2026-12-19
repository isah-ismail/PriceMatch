CREATE TABLE pricematch.retailer_mappings (
    source_id text PRIMARY KEY,
    retailer_id text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (btrim(source_id) <> ''),
    CHECK (btrim(retailer_id) <> '')
);

INSERT INTO pricematch.retailer_mappings
    (source_id, retailer_id)
VALUES
    ('pricematch_csv:beymen', 'beymen'),
    ('pricematch_csv:pozitif', 'pozitifteknoloji'),
    ('pricematch_csv:samsung', 'samsung');

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pricematch.retailer_mappings m
        LEFT JOIN public.retailers r
            ON r.id = m.retailer_id
        WHERE r.id IS NULL
    ) THEN
        RAISE EXCEPTION 'Unknown shared retailer ID';
    END IF;
END $$;

CREATE OR REPLACE VIEW pricematch.v_listings AS
SELECT
    l.id AS listing_id,
    l.product_id,
    l.listing_key,
    l.retailer_product_id,
    l.raw_product_id,
    l.source_id,
    r.id AS retailer_id,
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
    AND rp.category::text =
        lpad((l.raw_product_id / 10000000000)::text, 2, '0')
LEFT JOIN public.sources s
    ON s.id = l.source_id
LEFT JOIN pricematch.retailer_mappings m
    ON m.source_id = l.source_id
LEFT JOIN public.retailers r
    ON r.id = COALESCE(s.retailer_id, m.retailer_id)
LEFT JOIN pricematch.listing_specs ls
    ON ls.listing_id = l.id;
