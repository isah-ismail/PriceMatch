ALTER TABLE pricematch.listings
DROP CONSTRAINT listings_item_condition_check;

ALTER TABLE pricematch.listings
ADD CONSTRAINT listings_item_condition_check
CHECK (item_condition IN (
    'new', 'used', 'display',
    'refurbished', 'unknown'
));

ALTER TABLE pricematch.listings
ADD COLUMN first_seen_date date,
ADD COLUMN last_seen_date date;

ALTER TABLE pricematch.listings
ADD CONSTRAINT listings_seen_dates_check
CHECK (first_seen_date <= last_seen_date);

CREATE INDEX listings_retailer_product_idx
ON pricematch.listings(source_id, retailer_product_id);

CREATE TABLE pricematch.listing_specs (
    listing_id bigint PRIMARY KEY
        REFERENCES pricematch.listings(id)
        ON DELETE CASCADE,

    brand text,
    model_code text,
    family text,
    retailer_category text,
    color text,
    color_group text,

    storage_gb numeric CHECK (storage_gb > 0),
    ram_gb numeric CHECK (ram_gb > 0),
    screen_size_in numeric CHECK (screen_size_in > 0),

    capacity text,
    processor text,
    connectivity text,
    description text,

    is_bundle boolean,
    quality_status text
        CHECK (quality_status IN ('ok', 'exclude')),
    quality_reason text,

    attributes jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(attributes) = 'object'),

    source_record jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(source_record) = 'object'),

    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX listing_specs_model_code_idx
ON pricematch.listing_specs(model_code)
WHERE model_code IS NOT NULL;

CREATE INDEX listing_specs_matching_idx
ON pricematch.listing_specs(
    brand, family, storage_gb, color
);

CREATE INDEX listing_specs_attributes_idx
ON pricematch.listing_specs USING gin(attributes);
