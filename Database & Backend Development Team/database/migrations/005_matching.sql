CREATE TABLE pricematch.comparison_pairs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    dataset_name text NOT NULL,
    dataset_version text NOT NULL,
    external_pair_id text NOT NULL,

    listing_a_id bigint
        REFERENCES pricematch.listings(id)
        ON DELETE RESTRICT,
    listing_b_id bigint
        REFERENCES pricematch.listings(id)
        ON DELETE RESTRICT,

    external_listing_a text,
    external_listing_b text,

    manual_label text NOT NULL
        CHECK (manual_label IN (
            'same', 'different', 'comparable', 'unsure'
        )),

    manual_confidence text,
    manual_reason text,

    evaluation_split text
        CHECK (evaluation_split IN ('dev', 'test')),

    source_record jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(source_record) = 'object'),

    created_at timestamptz NOT NULL DEFAULT now(),

    CHECK (listing_a_id <> listing_b_id),

    UNIQUE (
        dataset_name,
        dataset_version,
        external_pair_id
    )
);

CREATE INDEX comparison_pairs_a_idx
ON pricematch.comparison_pairs(listing_a_id);

CREATE INDEX comparison_pairs_b_idx
ON pricematch.comparison_pairs(listing_b_id);

CREATE TABLE pricematch.matching_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    algorithm_name text NOT NULL,
    algorithm_version text NOT NULL,
    dataset_name text,

    evaluation_mode text
        CHECK (evaluation_mode IN (
            'exploratory', 'held_out', 'production'
        )),

    threshold numeric(5,4)
        CHECK (threshold BETWEEN 0 AND 1),

    parameters jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(parameters) = 'object'),

    metrics jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(metrics) = 'object'),

    status text NOT NULL DEFAULT 'running'
        CHECK (status IN (
            'running', 'completed', 'failed'
        )),

    started_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,

    CHECK (completed_at >= started_at)
);

CREATE TABLE pricematch.matching_predictions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    run_id bigint NOT NULL
        REFERENCES pricematch.matching_runs(id)
        ON DELETE CASCADE,

    comparison_pair_id bigint
        REFERENCES pricematch.comparison_pairs(id)
        ON DELETE RESTRICT,

    listing_a_id bigint NOT NULL
        REFERENCES pricematch.listings(id)
        ON DELETE RESTRICT,

    listing_b_id bigint NOT NULL
        REFERENCES pricematch.listings(id)
        ON DELETE RESTRICT,

    decision text NOT NULL
        CHECK (decision IN (
            'same', 'different', 'comparable',
            'review', 'unsure'
        )),

    similarity numeric(5,4)
        CHECK (similarity BETWEEN 0 AND 1),

    reason text,

    evidence jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(evidence) = 'object'),

    created_at timestamptz NOT NULL DEFAULT now(),

    CHECK (listing_a_id <> listing_b_id)
);

CREATE UNIQUE INDEX matching_predictions_pair_idx
ON pricematch.matching_predictions (
    run_id,
    LEAST(listing_a_id, listing_b_id),
    GREATEST(listing_a_id, listing_b_id)
);

CREATE INDEX matching_predictions_review_idx
ON pricematch.matching_predictions(run_id, decision);

CREATE INDEX matching_predictions_reference_idx
ON pricematch.matching_predictions(comparison_pair_id);

ALTER TABLE pricematch.match_reviews
ADD COLUMN prediction_id bigint
REFERENCES pricematch.matching_predictions(id)
ON DELETE SET NULL;

ALTER TABLE pricematch.match_reviews
ADD COLUMN review_reason text;

CREATE INDEX match_reviews_prediction_idx
ON pricematch.match_reviews(prediction_id);
