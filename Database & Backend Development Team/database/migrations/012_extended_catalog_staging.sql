CREATE TABLE pricematch.catalog_staging (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version text NOT NULL,
    source_file text NOT NULL,
    record_key text NOT NULL,
    retailer_id text NOT NULL,
    retailer_product_id text,
    original_name text NOT NULL,
    standardized_name text,
    coicop_code text,
    quality_status text NOT NULL,
    candidate_raw_product_id bigint,
    candidate_source_id text,
    linkage_status text NOT NULL DEFAULT 'pending',
    source_record jsonb NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (dataset_version, source_file, record_key),
    CHECK (jsonb_typeof(source_record) = 'object'),
    CHECK (linkage_status IN (
        'pending',
        'eligible_candidate',
        'duplicate_name',
        'no_exact_name',
        'ambiguous_raw',
        'category_conflict',
        'needs_review',
        'not_applicable'
    ))
);

CREATE INDEX catalog_staging_retailer_idx
ON pricematch.catalog_staging(retailer_id);

CREATE INDEX catalog_staging_linkage_idx
ON pricematch.catalog_staging(linkage_status);

CREATE TABLE pricematch.finance_fee_staging (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    catalog_record_id bigint NOT NULL
        REFERENCES pricematch.catalog_staging(id)
        ON DELETE CASCADE,
    observation_date date NOT NULL,
    fee_amount numeric(12,2) NOT NULL
        CHECK (fee_amount >= 0),
    currency char(3),
    source_file text NOT NULL,
    source_record jsonb NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (catalog_record_id, observation_date),
    CHECK (jsonb_typeof(source_record) = 'object')
);

CREATE TABLE pricematch.service_comparison_staging (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_version text NOT NULL,
    source_file text NOT NULL,
    source_row_number integer NOT NULL,
    retailer_a text NOT NULL,
    product_a text NOT NULL,
    price_a numeric,
    retailer_b text NOT NULL,
    product_b text NOT NULL,
    price_b numeric,
    similarity_score numeric,
    decision text NOT NULL,
    source_record jsonb NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (dataset_version, source_file, source_row_number),
    CHECK (jsonb_typeof(source_record) = 'object')
);
