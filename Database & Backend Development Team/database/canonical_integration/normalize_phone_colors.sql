UPDATE pricematch.listing_specs s
SET
    color = COALESCE(
        nullif(trim(s.color),''),
        v.specific_color
    ),
    color_group = v.normalized_color,
    attributes = s.attributes || jsonb_build_object(
        'color_normalization_source',
        'existing_catalog_convention'
    ),
    updated_at = now()
FROM (
    VALUES
        (45000, 'MG6L4TU/A', 'Sis Mavisi', 'Mavi'),
        (44999, 'MG6M4TU/A', 'Lavanta', 'Mor'),
        (44997, 'MG6N4TU/A', 'Ada Çayı', 'Yeşil')
) AS v(
    listing_id,
    model_code,
    specific_color,
    normalized_color
)
WHERE s.listing_id = v.listing_id
  AND s.model_code = v.model_code
  AND s.color_group = v.specific_color;

SELECT
    listing_id,
    model_code,
    color,
    color_group
FROM pricematch.listing_specs
WHERE listing_id IN (45000,44999,44997);
