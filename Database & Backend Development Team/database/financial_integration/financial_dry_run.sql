BEGIN ISOLATION LEVEL REPEATABLE READ;
SET LOCAL lock_timeout='15s';
SET LOCAL statement_timeout='30s';
\timing on
CREATE VIEW pricematch.v_financial_services AS
SELECT
    c.id AS service_id,
    c.retailer_id,
    r.name AS provider_name,
    c.original_name,
    COALESCE(
        nullif(trim(c.standardized_name),''),
        c.original_name
    ) AS service_name,
    nullif(c.source_record->>'model','') AS card_name,
    c.source_record->>'store_category' AS service_type,
    c.source_record->>'variant' AS service_variant,

    CASE
        WHEN c.source_record->>'store_category'
             = 'Annual club membership fee'
        THEN 'club_membership_fee'
        ELSE 'annual_card_fee'
    END AS fee_type,

    CASE
        WHEN c.source_record->>'variant' ILIKE 'Asıl Kart%'
        THEN 'primary'
        WHEN c.source_record->>'variant' ILIKE 'Ek Kart%'
        THEN 'supplementary'
        ELSE 'not_applicable'
    END AS card_role,

    CASE
        WHEN c.source_record->>'variant'
             ILIKE '%İlk Yıldan Sonra%'
        THEN 'subsequent_years'
        WHEN c.source_record->>'variant'
             ILIKE '%İlk Yıl%'
        THEN 'first_year'
        ELSE 'unspecified'
    END AS fee_period,

    CASE
        WHEN c.source_record->>'store_category'
             = 'Annual club membership fee'
        THEN 147::bigint
        ELSE 148::bigint
    END AS category_id,

    c.quality_status,
    nullif(c.source_record->>'review_reason','')
        AS review_reason,

    CASE
        WHEN c.source_record->>'review_reason'
             ILIKE '%closed to new applications%'
        THEN 'closed'
        ELSE 'unknown'
    END AS application_status,

    nullif(c.source_record->>'product_url','')
        AS product_url,

    c.dataset_version,
    c.source_file,
    c.record_key

FROM pricematch.catalog_staging c
JOIN public.retailers r
    ON r.id=c.retailer_id
WHERE c.linkage_status='not_applicable'
  AND c.retailer_id IN (
      'akbank','denizbank','garantibbva'
  )
  AND c.source_record->>'store_category' IN (
      'Annual Credit Card Membership Fee',
      'Asıl Kart Üyelik Ücreti (ilk yıldan sonra)',
      'İlk Yıl Asıl Kart Ücreti',
      'İlk Yıl Ek Kart Ücreti',
      'Ek Kart Üyelik Ücreti (ilk yıldan sonra)',
      'Annual card fee',
      'Annual club membership fee'
  );


CREATE VIEW pricematch.v_financial_fee_history AS
SELECT
    f.id AS observation_id,
    s.service_id,
    s.retailer_id,
    s.provider_name,
    f.observation_date,
    f.fee_amount,

    CASE
        WHEN f.currency IS NOT NULL
        THEN f.currency::text
        WHEN s.original_name ~*
             '(^|[^[:alnum:]])(TL|TRY)([^[:alnum:]]|$)'
         AND s.original_name !~*
             '(^|[^[:alnum:]])(USD|EUR|GBP)([^[:alnum:]]|$)'
        THEN 'TRY'
        ELSE NULL
    END AS currency,

    CASE
        WHEN f.currency IS NOT NULL
        THEN 'recorded_currency'
        WHEN s.original_name ~*
             '(^|[^[:alnum:]])(TL|TRY)([^[:alnum:]]|$)'
         AND s.original_name !~*
             '(^|[^[:alnum:]])(USD|EUR|GBP)([^[:alnum:]]|$)'
        THEN 'explicit_source_name'
        ELSE 'unknown'
    END AS currency_source,

    f.fee_amount=0 AS is_zero_fee,
    f.source_file

FROM pricematch.finance_fee_staging f
JOIN pricematch.v_financial_services s
    ON s.service_id=f.catalog_record_id;


CREATE VIEW pricematch.v_financial_latest_fees AS
SELECT
    s.*,
    f.observation_id,
    f.observation_date,
    f.fee_amount,
    f.currency,
    f.currency_source,
    f.is_zero_fee,
    CURRENT_DATE-f.observation_date AS fee_age_days
FROM pricematch.v_financial_services s
LEFT JOIN (
    SELECT DISTINCT ON (h.service_id)
        h.*
    FROM pricematch.v_financial_fee_history h
    ORDER BY
        h.service_id,
        h.observation_date DESC,
        h.observation_id DESC
) f ON f.service_id=s.service_id;



CREATE TABLE pricematch.financial_comparison_links (
    comparison_id bigint PRIMARY KEY
        REFERENCES pricematch.service_comparison_staging(id)
        ON DELETE CASCADE,

    service_a_id bigint NOT NULL
        REFERENCES pricematch.catalog_staging(id)
        ON DELETE RESTRICT,

    service_b_id bigint NOT NULL
        REFERENCES pricematch.catalog_staging(id)
        ON DELETE RESTRICT,

    created_at timestamptz NOT NULL DEFAULT now(),

    CHECK (service_a_id <> service_b_id)
);

CREATE INDEX idx_financial_links_a
ON pricematch.financial_comparison_links(service_a_id);

CREATE INDEX idx_financial_links_b
ON pricematch.financial_comparison_links(service_b_id);


CREATE VIEW pricematch.v_financial_comparisons AS
WITH latest_fees AS MATERIALIZED (
    SELECT *
    FROM pricematch.v_financial_latest_fees
)
SELECT
    m.id AS comparison_id,
    a.service_id AS service_a_id,
    b.service_id AS service_b_id,
    a.provider_name AS provider_a,
    b.provider_name AS provider_b,
    a.service_name AS service_a,
    b.service_name AS service_b,
    m.price_a AS recorded_fee_a,
    m.price_b AS recorded_fee_b,
    a.fee_amount AS latest_fee_a,
    b.fee_amount AS latest_fee_b,
    a.currency AS currency_a,
    b.currency AS currency_b,
    a.observation_date AS observation_date_a,
    b.observation_date AS observation_date_b,
    a.card_role AS card_role_a,
    b.card_role AS card_role_b,
    a.fee_period AS fee_period_a,
    b.fee_period AS fee_period_b,
    a.quality_status AS quality_a,
    b.quality_status AS quality_b,
    m.similarity_score AS raw_similarity_score,
    m.similarity_score / 100.0 AS normalized_similarity_score,
    m.decision,
    m.dataset_version,
    m.source_row_number,

    (
        m.decision='comparable_service'
        AND a.quality_status='clean'
        AND b.quality_status='clean'
        AND a.fee_type=b.fee_type
        AND a.card_role=b.card_role
        AND a.card_role IN ('primary','supplementary')
        AND a.fee_period=b.fee_period
        AND a.fee_period<>'unspecified'
        AND a.currency IS NOT NULL
        AND a.currency=b.currency
        AND a.fee_amount=m.price_a
        AND b.fee_amount=m.price_b
    ) IS TRUE AS passes_basic_fee_checks


FROM pricematch.financial_comparison_links l
JOIN pricematch.service_comparison_staging m
    ON m.id=l.comparison_id
JOIN latest_fees a
    ON a.service_id=l.service_a_id
JOIN latest_fees b
    ON b.service_id=l.service_b_id;
CREATE TEMP TABLE financial_service_keys AS
SELECT
    lower(trim(retailer_id)) AS retailer_key,
    lower(trim(original_name)) AS name_key,
    min(service_id) AS service_id
FROM pricematch.v_financial_services
GROUP BY 1,2
HAVING count(*)=1;

CREATE UNIQUE INDEX
ON financial_service_keys(retailer_key,name_key);

ANALYZE financial_service_keys;

INSERT INTO pricematch.financial_comparison_links (
    comparison_id,
    service_a_id,
    service_b_id
)
SELECT
    m.id,
    a.service_id,
    b.service_id
FROM pricematch.service_comparison_staging m
JOIN financial_service_keys a
    ON a.retailer_key=lower(trim(m.retailer_a))
   AND a.name_key=lower(trim(m.product_a))
JOIN financial_service_keys b
    ON b.retailer_key=lower(trim(m.retailer_b))
   AND b.name_key=lower(trim(m.product_b));

ANALYZE pricematch.financial_comparison_links;

DO $$
BEGIN
    IF (
        SELECT count(*)
        FROM pricematch.financial_comparison_links
    ) <> 52232 THEN
        RAISE EXCEPTION 'Incomplete financial comparison links';
    END IF;
END $$;

SELECT count(*) AS stored_comparison_links
FROM pricematch.financial_comparison_links;
SELECT count(*) AS linked_comparisons FROM pricematch.v_financial_comparisons;
DO $$
BEGIN
    IF (SELECT count(*)
        FROM pricematch.v_financial_services) <> 477
    THEN
        RAISE EXCEPTION 'Unexpected financial catalog count';
    END IF;

    IF (SELECT count(*)
        FROM pricematch.v_financial_fee_history) <> 477
    THEN
        RAISE EXCEPTION 'Unexpected fee history count';
    END IF;

    IF (SELECT count(*)
        FROM pricematch.v_financial_latest_fees) <> 477
    THEN
        RAISE EXCEPTION 'Unexpected latest fee count';
    END IF;

    IF (SELECT count(*)
        FROM pricematch.v_financial_comparisons) <> 52232
    THEN
        RAISE EXCEPTION 'Unexpected comparison count';
    END IF;

    IF (SELECT count(*)
        FROM pricematch.v_financial_fee_history
        WHERE is_zero_fee) <> 46
    THEN
        RAISE EXCEPTION 'Zero fees not preserved';
    END IF;

    IF (SELECT count(*)
        FROM pricematch.v_financial_services
        WHERE quality_status='clean') <> 464
    THEN
        RAISE EXCEPTION 'Unexpected clean service count';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pricematch.v_financial_services s
        LEFT JOIN pricematch.categories c
            ON c.id=s.category_id
        WHERE c.id IS NULL
    ) THEN
        RAISE EXCEPTION 'Invalid financial category';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pricematch.v_financial_comparisons
        WHERE service_a_id=service_b_id
           OR provider_a=provider_b
    ) THEN
        RAISE EXCEPTION 'Invalid cross-provider comparison';
    END IF;
END $$;

SELECT
    retailer_id,
    fee_type,
    card_role,
    fee_period,
    quality_status,
    count(*) AS services
FROM pricematch.v_financial_services
GROUP BY 1,2,3,4,5
ORDER BY 1,2,3,4,5;

SELECT
    retailer_id,
    currency,
    currency_source,
    count(*) AS observations
FROM pricematch.v_financial_fee_history
GROUP BY 1,2,3
ORDER BY 1,2;

SELECT
    decision,
    count(*) AS comparisons,
    count(*) FILTER (
        WHERE passes_basic_fee_checks
    ) AS passes_basic_checks
FROM pricematch.v_financial_comparisons
GROUP BY decision
ORDER BY comparisons DESC;
ROLLBACK;
