CREATE FUNCTION pricematch.check_category_cycle()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.parent_id IS NULL THEN
        RETURN NEW;
    END IF;

    IF EXISTS (
        WITH RECURSIVE ancestors AS (
            SELECT id, parent_id
            FROM pricematch.categories
            WHERE id = NEW.parent_id

            UNION

            SELECT c.id, c.parent_id
            FROM pricematch.categories c
            JOIN ancestors a ON c.id = a.parent_id
        )
        SELECT 1 FROM ancestors
        WHERE id = NEW.id
    ) THEN
        RAISE EXCEPTION 'Category hierarchy cycle detected';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER categories_cycle_check
BEFORE INSERT OR UPDATE OF parent_id
ON pricematch.categories
FOR EACH ROW
EXECUTE FUNCTION pricematch.check_category_cycle();

ALTER TABLE pricematch.listings
ADD CONSTRAINT listings_id_product_unique
UNIQUE (id, product_id);

ALTER TABLE pricematch.price_alerts
ADD CONSTRAINT price_alerts_listing_product_fkey
FOREIGN KEY (listing_id, product_id)
REFERENCES pricematch.listings(id, product_id)
ON DELETE CASCADE;

ALTER TABLE pricematch.listings
ADD CONSTRAINT listings_raw_category_check
CHECK (
    raw_product_id IS NULL
    OR raw_product_id / 10000000000 BETWEEN 1 AND 13
);

ALTER TABLE pricematch.listings
ADD CONSTRAINT listings_identity_nonblank
CHECK (
    btrim(source_id) <> ''
    AND btrim(listing_key) <> ''
);

CREATE INDEX favorites_product_idx
ON pricematch.favorites(product_id);

CREATE INDEX price_alerts_user_idx
ON pricematch.price_alerts(user_id);

CREATE INDEX price_alerts_listing_idx
ON pricematch.price_alerts(listing_id);

CREATE FUNCTION pricematch.check_prediction_pair()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.comparison_pair_id IS NOT NULL
       AND NOT EXISTS (
        SELECT 1
        FROM pricematch.comparison_pairs c
        WHERE c.id = NEW.comparison_pair_id
        AND (
            (c.listing_a_id = NEW.listing_a_id
             AND c.listing_b_id = NEW.listing_b_id)
            OR
            (c.listing_a_id = NEW.listing_b_id
             AND c.listing_b_id = NEW.listing_a_id)
        )
    ) THEN
        RAISE EXCEPTION
            'Prediction does not match reference pair';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER matching_predictions_pair_check
BEFORE INSERT OR UPDATE
ON pricematch.matching_predictions
FOR EACH ROW
EXECUTE FUNCTION pricematch.check_prediction_pair();

ALTER TABLE pricematch.matching_runs
ADD CONSTRAINT matching_runs_completion_check
CHECK (
    (status = 'running' AND completed_at IS NULL)
    OR
    (status IN ('completed', 'failed')
     AND completed_at IS NOT NULL)
);

CREATE INDEX matching_predictions_a_idx
ON pricematch.matching_predictions(listing_a_id);

CREATE INDEX matching_predictions_b_idx
ON pricematch.matching_predictions(listing_b_id);
