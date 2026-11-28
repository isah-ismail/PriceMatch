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
