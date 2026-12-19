CREATE TABLE pricematch.product_canonical_map (
    original_product_id bigint PRIMARY KEY
        REFERENCES pricematch.products(id)
        ON DELETE RESTRICT,

    canonical_product_id bigint NOT NULL
        REFERENCES pricematch.products(id)
        ON DELETE RESTRICT,

    matching_run_id bigint NOT NULL
        REFERENCES pricematch.matching_runs(id)
        ON DELETE RESTRICT,

    identity_key text NOT NULL,
    method text NOT NULL,
    original_category_id bigint
        REFERENCES pricematch.categories(id),

    created_at timestamptz NOT NULL DEFAULT now(),

    CHECK (original_product_id <> canonical_product_id),
    CHECK (length(trim(identity_key)) > 0)
);

CREATE INDEX idx_canonical_map_target
ON pricematch.product_canonical_map(canonical_product_id);

CREATE VIEW pricematch.v_canonical_products AS
SELECT p.*
FROM pricematch.products p
WHERE NOT EXISTS (
    SELECT 1
    FROM pricematch.product_canonical_map m
    WHERE m.original_product_id = p.id
);

CREATE TABLE pricematch.canonical_listing_audit (
    listing_id bigint PRIMARY KEY
        REFERENCES pricematch.listings(id),
    original_product_id bigint NOT NULL
        REFERENCES pricematch.products(id),
    original_category_id bigint
        REFERENCES pricematch.categories(id),
    matching_run_id bigint NOT NULL
        REFERENCES pricematch.matching_runs(id),
    original_product_updated_at timestamptz NOT NULL,
    original_listing_specs jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
