CREATE TABLE pricematch.categories (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_id bigint REFERENCES pricematch.categories(id)
        ON DELETE RESTRICT,
    name text NOT NULL CHECK (btrim(name) <> ''),
    slug text NOT NULL UNIQUE CHECK (btrim(slug) <> ''),
    description text,
    sort_order integer NOT NULL DEFAULT 0,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (parent_id IS NULL OR parent_id <> id),
    UNIQUE NULLS NOT DISTINCT (parent_id, name)
);

CREATE INDEX categories_parent_idx
ON pricematch.categories(parent_id);

CREATE TABLE pricematch.category_mappings (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id bigint NOT NULL
        REFERENCES pricematch.categories(id)
        ON DELETE CASCADE,
    coicop_code text,
    source_id text,
    retailer_category text,
    mapping_method text NOT NULL DEFAULT 'manual'
        CHECK (mapping_method IN
            ('manual', 'rules', 'model')),
    confidence numeric(5,4)
        CHECK (confidence BETWEEN 0 AND 1),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (
        coicop_code IS NOT NULL
        OR retailer_category IS NOT NULL
    ),
    CHECK (
        retailer_category IS NULL
        OR source_id IS NOT NULL
    ),
    CHECK (
        coicop_code IS NULL
        OR coicop_code ~ '^([0-9]{2,5}|[0-9]{7})$'
    ),
    CHECK (
        retailer_category IS NULL
        OR btrim(retailer_category) <> ''
    ),
    UNIQUE NULLS NOT DISTINCT (
        category_id, coicop_code,
        source_id, retailer_category
    )
);

CREATE INDEX category_mappings_coicop_idx
ON pricematch.category_mappings(coicop_code);

CREATE INDEX category_mappings_source_idx
ON pricematch.category_mappings(
    source_id, retailer_category
);

ALTER TABLE pricematch.products
ADD COLUMN category_id bigint
REFERENCES pricematch.categories(id)
ON DELETE RESTRICT;

CREATE INDEX products_category_idx
ON pricematch.products(category_id);
