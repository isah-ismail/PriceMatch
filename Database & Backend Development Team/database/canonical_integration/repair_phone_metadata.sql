CREATE TEMP TABLE phone_metadata_repairs (
    listing_id bigint PRIMARY KEY,
    model_code text NOT NULL,
    storage_gb numeric,
    color_group text
);

INSERT INTO phone_metadata_repairs VALUES
(45001, 'MG6J4TU/A', 256, NULL),
(45000, 'MG6L4TU/A', NULL, 'Sis Mavisi'),
(44999, 'MG6M4TU/A', NULL, 'Lavanta'),
(44997, 'MG6N4TU/A', NULL, 'Ada Çayı'),
(45057, 'MJXN4TU/A', 256, 'Siyah'),
(45065, 'MJXT4TU/A', 512, 'Siyah'),
(45064, 'MJXU4TU/A', 512, 'Gümüş'),
(45053, 'MJXX4TU/A', 1024, 'Siyah'),
(45052, 'MJXY4TU/A', 1024, 'Gümüş');

DO $$
BEGIN
    IF (
        SELECT count(*)
        FROM phone_metadata_repairs r
        JOIN pricematch.listing_specs s
          ON s.listing_id = r.listing_id
        JOIN pricematch.listings l
          ON l.id = r.listing_id
        WHERE upper(trim(s.model_code)) = r.model_code
          AND strpos(l.title, r.model_code) > 0
          AND (
              r.color_group IS NULL
              OR strpos(l.title, r.color_group) > 0
          )
          AND (
              r.storage_gb IS NULL
              OR (
                  r.storage_gb = 1024
                  AND l.title LIKE '%1TB%'
              )
              OR (
                  r.storage_gb <> 1024
                  AND strpos(
                      l.title,
                      r.storage_gb::text || 'GB'
                  ) > 0
              )
          )
    ) <> 9 THEN
        RAISE EXCEPTION 'Metadata repair validation failed';
    END IF;
END $$;

UPDATE pricematch.listing_specs s
SET
    storage_gb = COALESCE(s.storage_gb, r.storage_gb),
    color_group = COALESCE(
        nullif(trim(s.color_group),''),
        r.color_group
    ),
    attributes = s.attributes || jsonb_build_object(
        'metadata_repair_source', 'listing_title',
        'metadata_repair_model', r.model_code
    ),
    updated_at = now()
FROM phone_metadata_repairs r
WHERE s.listing_id = r.listing_id;

SELECT
    s.listing_id,
    s.model_code,
    s.storage_gb,
    s.color_group
FROM pricematch.listing_specs s
JOIN phone_metadata_repairs r
    ON r.listing_id = s.listing_id
ORDER BY s.listing_id;
