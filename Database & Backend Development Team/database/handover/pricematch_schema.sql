--
-- PostgreSQL database dump
--

\restrict 17h4DhInSmRS7Y980fIjbzs91Rrbotp3GEfe3cvJp9oTxZyc5ZJp1MTwudvZePJ

-- Dumped from database version 16.16 (Ubuntu 16.16-1.pgdg22.04+1)
-- Dumped by pg_dump version 16.16 (Ubuntu 16.16-1.pgdg22.04+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: pricematch; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA pricematch;


--
-- Name: check_category_cycle(); Type: FUNCTION; Schema: pricematch; Owner: -
--

CREATE FUNCTION pricematch.check_category_cycle() RETURNS trigger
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


--
-- Name: check_prediction_pair(); Type: FUNCTION; Schema: pricematch; Owner: -
--

CREATE FUNCTION pricematch.check_prediction_pair() RETURNS trigger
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


--
-- Name: get_inflation_latest_price(bigint, character); Type: FUNCTION; Schema: pricematch; Owner: -
--

CREATE FUNCTION pricematch.get_inflation_latest_price(p_raw_product_id bigint, p_category character) RETURNS TABLE(raw_product_id bigint, raw_category character, price numeric, price_date date)
    LANGUAGE sql STABLE
    AS $$
    SELECT p.raw_product_id,
           p.raw_category,
           p.price,
           p.price_date
    FROM pricematch.v_inflation_price_history p
    WHERE p.raw_product_id = p_raw_product_id
      AND p.raw_category = p_category
      AND p.price_date <= CURRENT_DATE
    ORDER BY p.price_date DESC
    LIMIT 1;
$$;


--
-- Name: refresh_latest_prices(); Type: FUNCTION; Schema: pricematch; Owner: -
--

CREATE FUNCTION pricematch.refresh_latest_prices() RETURNS void
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO 'pg_catalog', 'pg_temp'
    AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY
        pricematch.mv_combined_latest_prices;

    ANALYZE pricematch.mv_combined_latest_prices;
END;
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alert_events; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.alert_events (
    id bigint NOT NULL,
    alert_id bigint NOT NULL,
    observed_price numeric(12,2) NOT NULL,
    price_date date NOT NULL,
    triggered_at timestamp with time zone DEFAULT now() NOT NULL,
    delivery_status text DEFAULT 'pending'::text NOT NULL,
    delivered_at timestamp with time zone,
    CONSTRAINT alert_events_delivery_status_check CHECK ((delivery_status = ANY (ARRAY['pending'::text, 'sent'::text, 'failed'::text]))),
    CONSTRAINT alert_events_observed_price_check CHECK ((observed_price > (0)::numeric))
);


--
-- Name: alert_events_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.alert_events ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.alert_events_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: canonical_listing_audit; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.canonical_listing_audit (
    listing_id bigint NOT NULL,
    original_product_id bigint NOT NULL,
    original_category_id bigint,
    matching_run_id bigint NOT NULL,
    original_product_updated_at timestamp with time zone NOT NULL,
    original_listing_specs jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: catalog_staging; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.catalog_staging (
    id bigint NOT NULL,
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
    linkage_status text DEFAULT 'pending'::text NOT NULL,
    source_record jsonb NOT NULL,
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT catalog_staging_linkage_status_check CHECK ((linkage_status = ANY (ARRAY['pending'::text, 'eligible_candidate'::text, 'duplicate_name'::text, 'no_exact_name'::text, 'ambiguous_raw'::text, 'category_conflict'::text, 'needs_review'::text, 'not_applicable'::text]))),
    CONSTRAINT catalog_staging_source_record_check CHECK ((jsonb_typeof(source_record) = 'object'::text))
);


--
-- Name: catalog_staging_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.catalog_staging ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.catalog_staging_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: categories; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.categories (
    id bigint NOT NULL,
    parent_id bigint,
    name text NOT NULL,
    slug text NOT NULL,
    description text,
    sort_order integer DEFAULT 0 NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT categories_check CHECK (((parent_id IS NULL) OR (parent_id <> id))),
    CONSTRAINT categories_name_check CHECK ((btrim(name) <> ''::text)),
    CONSTRAINT categories_slug_check CHECK ((btrim(slug) <> ''::text))
);


--
-- Name: categories_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.categories ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.categories_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: category_mappings; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.category_mappings (
    id bigint NOT NULL,
    category_id bigint NOT NULL,
    coicop_code text,
    source_id text,
    retailer_category text,
    mapping_method text DEFAULT 'manual'::text NOT NULL,
    confidence numeric(5,4),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT category_mappings_check CHECK (((coicop_code IS NOT NULL) OR (retailer_category IS NOT NULL))),
    CONSTRAINT category_mappings_check1 CHECK (((retailer_category IS NULL) OR (source_id IS NOT NULL))),
    CONSTRAINT category_mappings_coicop_code_check CHECK (((coicop_code IS NULL) OR (coicop_code ~ '^([0-9]{2,5}|[0-9]{7})$'::text))),
    CONSTRAINT category_mappings_confidence_check CHECK (((confidence >= (0)::numeric) AND (confidence <= (1)::numeric))),
    CONSTRAINT category_mappings_mapping_method_check CHECK ((mapping_method = ANY (ARRAY['manual'::text, 'rules'::text, 'model'::text]))),
    CONSTRAINT category_mappings_retailer_category_check CHECK (((retailer_category IS NULL) OR (btrim(retailer_category) <> ''::text)))
);


--
-- Name: category_mappings_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.category_mappings ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.category_mappings_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: comparison_pairs; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.comparison_pairs (
    id bigint NOT NULL,
    dataset_name text NOT NULL,
    dataset_version text NOT NULL,
    external_pair_id text NOT NULL,
    listing_a_id bigint,
    listing_b_id bigint,
    external_listing_a text,
    external_listing_b text,
    manual_label text NOT NULL,
    manual_confidence text,
    manual_reason text,
    evaluation_split text,
    source_record jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT comparison_pairs_check CHECK ((listing_a_id <> listing_b_id)),
    CONSTRAINT comparison_pairs_evaluation_split_check CHECK ((evaluation_split = ANY (ARRAY['dev'::text, 'test'::text]))),
    CONSTRAINT comparison_pairs_manual_label_check CHECK ((manual_label = ANY (ARRAY['same'::text, 'different'::text, 'comparable'::text, 'unsure'::text]))),
    CONSTRAINT comparison_pairs_source_record_check CHECK ((jsonb_typeof(source_record) = 'object'::text))
);


--
-- Name: comparison_pairs_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.comparison_pairs ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.comparison_pairs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: favorites; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.favorites (
    user_id uuid NOT NULL,
    product_id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: finance_fee_staging; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.finance_fee_staging (
    id bigint NOT NULL,
    catalog_record_id bigint NOT NULL,
    observation_date date NOT NULL,
    fee_amount numeric(12,2) NOT NULL,
    currency character(3),
    source_file text NOT NULL,
    source_record jsonb NOT NULL,
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT finance_fee_staging_fee_amount_check CHECK ((fee_amount >= (0)::numeric)),
    CONSTRAINT finance_fee_staging_source_record_check CHECK ((jsonb_typeof(source_record) = 'object'::text))
);


--
-- Name: finance_fee_staging_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.finance_fee_staging ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.finance_fee_staging_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: financial_comparison_links; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.financial_comparison_links (
    comparison_id bigint NOT NULL,
    service_a_id bigint NOT NULL,
    service_b_id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT financial_comparison_links_check CHECK ((service_a_id <> service_b_id))
);


--
-- Name: listing_specs; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.listing_specs (
    listing_id bigint NOT NULL,
    brand text,
    model_code text,
    family text,
    retailer_category text,
    color text,
    color_group text,
    storage_gb numeric,
    ram_gb numeric,
    screen_size_in numeric,
    capacity text,
    processor text,
    connectivity text,
    description text,
    is_bundle boolean,
    quality_status text,
    quality_reason text,
    attributes jsonb DEFAULT '{}'::jsonb NOT NULL,
    source_record jsonb DEFAULT '{}'::jsonb NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT listing_specs_attributes_check CHECK ((jsonb_typeof(attributes) = 'object'::text)),
    CONSTRAINT listing_specs_quality_status_check CHECK ((quality_status = ANY (ARRAY['ok'::text, 'exclude'::text]))),
    CONSTRAINT listing_specs_ram_gb_check CHECK ((ram_gb > (0)::numeric)),
    CONSTRAINT listing_specs_screen_size_in_check CHECK ((screen_size_in > (0)::numeric)),
    CONSTRAINT listing_specs_source_record_check CHECK ((jsonb_typeof(source_record) = 'object'::text)),
    CONSTRAINT listing_specs_storage_gb_check CHECK ((storage_gb > (0)::numeric))
);


--
-- Name: listings; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.listings (
    id bigint NOT NULL,
    product_id bigint,
    source_id text NOT NULL,
    raw_product_id bigint,
    listing_key text NOT NULL,
    retailer_product_id text,
    title text NOT NULL,
    product_url text,
    image_url text,
    item_condition text DEFAULT 'new'::text NOT NULL,
    currency character(3) DEFAULT 'TRY'::bpchar NOT NULL,
    in_stock boolean,
    availability_checked_at timestamp with time zone,
    last_seen_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    first_seen_date date,
    last_seen_date date,
    CONSTRAINT listings_identity_nonblank CHECK (((btrim(source_id) <> ''::text) AND (btrim(listing_key) <> ''::text))),
    CONSTRAINT listings_item_condition_check CHECK ((item_condition = ANY (ARRAY['new'::text, 'used'::text, 'display'::text, 'refurbished'::text, 'unknown'::text]))),
    CONSTRAINT listings_raw_category_check CHECK (((raw_product_id IS NULL) OR (((raw_product_id / '10000000000'::bigint) >= 1) AND ((raw_product_id / '10000000000'::bigint) <= 13)))),
    CONSTRAINT listings_raw_product_id_check CHECK (((raw_product_id IS NULL) OR (raw_product_id > 0))),
    CONSTRAINT listings_seen_dates_check CHECK ((first_seen_date <= last_seen_date)),
    CONSTRAINT listings_title_check CHECK ((btrim(title) <> ''::text))
);


--
-- Name: listings_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.listings ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.listings_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: match_reviews; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.match_reviews (
    id bigint NOT NULL,
    listing_id bigint NOT NULL,
    proposed_product_id bigint NOT NULL,
    method text NOT NULL,
    confidence numeric(5,4),
    status text DEFAULT 'pending'::text NOT NULL,
    reviewed_by uuid,
    reviewed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    prediction_id bigint,
    review_reason text,
    CONSTRAINT match_reviews_check CHECK ((((status = 'pending'::text) AND (reviewed_at IS NULL)) OR (status <> 'pending'::text))),
    CONSTRAINT match_reviews_confidence_check CHECK (((confidence >= (0)::numeric) AND (confidence <= (1)::numeric))),
    CONSTRAINT match_reviews_method_check CHECK ((method = ANY (ARRAY['manual'::text, 'rules'::text, 'model'::text]))),
    CONSTRAINT match_reviews_status_check CHECK ((status = ANY (ARRAY['pending'::text, 'approved'::text, 'rejected'::text])))
);


--
-- Name: match_reviews_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.match_reviews ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.match_reviews_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: matching_predictions; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.matching_predictions (
    id bigint NOT NULL,
    run_id bigint NOT NULL,
    comparison_pair_id bigint,
    listing_a_id bigint NOT NULL,
    listing_b_id bigint NOT NULL,
    decision text NOT NULL,
    similarity numeric(5,4),
    reason text,
    evidence jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT matching_predictions_check CHECK ((listing_a_id <> listing_b_id)),
    CONSTRAINT matching_predictions_decision_check CHECK ((decision = ANY (ARRAY['same'::text, 'different'::text, 'comparable'::text, 'review'::text, 'unsure'::text]))),
    CONSTRAINT matching_predictions_evidence_check CHECK ((jsonb_typeof(evidence) = 'object'::text)),
    CONSTRAINT matching_predictions_similarity_check CHECK (((similarity >= (0)::numeric) AND (similarity <= (1)::numeric)))
);


--
-- Name: matching_predictions_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.matching_predictions ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.matching_predictions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: matching_runs; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.matching_runs (
    id bigint NOT NULL,
    algorithm_name text NOT NULL,
    algorithm_version text NOT NULL,
    dataset_name text,
    evaluation_mode text,
    threshold numeric(5,4),
    parameters jsonb DEFAULT '{}'::jsonb NOT NULL,
    metrics jsonb DEFAULT '{}'::jsonb NOT NULL,
    status text DEFAULT 'running'::text NOT NULL,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone,
    CONSTRAINT matching_runs_check CHECK ((completed_at >= started_at)),
    CONSTRAINT matching_runs_completion_check CHECK ((((status = 'running'::text) AND (completed_at IS NULL)) OR ((status = ANY (ARRAY['completed'::text, 'failed'::text])) AND (completed_at IS NOT NULL)))),
    CONSTRAINT matching_runs_evaluation_mode_check CHECK ((evaluation_mode = ANY (ARRAY['exploratory'::text, 'held_out'::text, 'production'::text]))),
    CONSTRAINT matching_runs_metrics_check CHECK ((jsonb_typeof(metrics) = 'object'::text)),
    CONSTRAINT matching_runs_parameters_check CHECK ((jsonb_typeof(parameters) = 'object'::text)),
    CONSTRAINT matching_runs_status_check CHECK ((status = ANY (ARRAY['running'::text, 'completed'::text, 'failed'::text]))),
    CONSTRAINT matching_runs_threshold_check CHECK (((threshold >= (0)::numeric) AND (threshold <= (1)::numeric)))
);


--
-- Name: matching_runs_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.matching_runs ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.matching_runs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: retailer_mappings; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.retailer_mappings (
    source_id text NOT NULL,
    retailer_id text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT retailer_mappings_retailer_id_check CHECK ((btrim(retailer_id) <> ''::text)),
    CONSTRAINT retailer_mappings_source_id_check CHECK ((btrim(source_id) <> ''::text))
);


--
-- Name: sample_prices; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.sample_prices (
    listing_id bigint NOT NULL,
    price_date date NOT NULL,
    price numeric(12,2) NOT NULL,
    currency character(3) NOT NULL,
    source_file text NOT NULL,
    source_record jsonb DEFAULT '{}'::jsonb NOT NULL,
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT sample_prices_currency_check CHECK ((currency ~ '^[A-Z]{3}$'::text)),
    CONSTRAINT sample_prices_price_check CHECK ((price > (0)::numeric)),
    CONSTRAINT sample_prices_source_record_check CHECK ((jsonb_typeof(source_record) = 'object'::text))
);


--
-- Name: v_listings; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_listings AS
 SELECT l.id AS listing_id,
    l.product_id,
    l.listing_key,
    l.retailer_product_id,
    l.raw_product_id,
    l.source_id,
    r.id AS retailer_id,
    COALESCE(r.name, s.name, l.source_id) AS retailer_name,
    r.website AS retailer_website,
    rp.category AS raw_category,
    rp.coicop_code,
    l.title,
    l.product_url,
    l.image_url,
    l.item_condition,
    l.currency,
    l.in_stock,
    l.availability_checked_at,
    l.last_seen_at,
    ls.brand,
    ls.model_code,
    ls.family,
    ls.retailer_category,
    ls.color,
    ls.color_group,
    ls.storage_gb,
    ls.ram_gb,
    ls.screen_size_in,
    ls.capacity,
    ls.processor,
    ls.connectivity,
    ls.description,
    ls.is_bundle,
    ls.quality_status,
    ls.quality_reason,
    ls.attributes
   FROM (((((pricematch.listings l
     LEFT JOIN public.raw_products rp ON (((rp.id = l.raw_product_id) AND (rp.source_id = l.source_id) AND ((rp.category)::text = lpad(((l.raw_product_id / '10000000000'::bigint))::text, 2, '0'::text)))))
     LEFT JOIN public.sources s ON ((s.id = l.source_id)))
     LEFT JOIN pricematch.retailer_mappings m ON ((m.source_id = l.source_id)))
     LEFT JOIN public.retailers r ON ((r.id = COALESCE(s.retailer_id, m.retailer_id))))
     LEFT JOIN pricematch.listing_specs ls ON ((ls.listing_id = l.id)));


--
-- Name: v_combined_latest_prices; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_combined_latest_prices AS
 SELECT l.listing_id,
    l.product_id,
    l.listing_key,
    l.retailer_product_id,
    l.raw_product_id,
    l.source_id,
    l.retailer_id,
    l.retailer_name,
    l.retailer_website,
    l.raw_category,
    l.coicop_code,
    l.title,
    l.product_url,
    l.image_url,
    l.item_condition,
    l.currency,
    l.in_stock,
    l.availability_checked_at,
    l.last_seen_at,
    l.brand,
    l.model_code,
    l.family,
    l.retailer_category,
    l.color,
    l.color_group,
    l.storage_gb,
    l.ram_gb,
    l.screen_size_in,
    l.capacity,
    l.processor,
    l.connectivity,
    l.description,
    l.is_bundle,
    l.quality_status,
    l.quality_reason,
    l.attributes,
    p.price AS latest_price,
    p.price_date,
    (CURRENT_DATE - p.price_date) AS price_age_days,
    p.price_source
   FROM (pricematch.v_listings l
     LEFT JOIN LATERAL ( SELECT candidate.price,
            candidate.price_date,
            candidate.price_source
           FROM (( SELECT rp.price,
                    rp.price_date,
                    'shared_inflation'::text AS price_source,
                    1 AS priority
                   FROM public.raw_prices rp
                  WHERE ((rp.raw_product_id = l.raw_product_id) AND (rp.category = l.raw_category))
                  ORDER BY rp.price_date DESC
                 LIMIT 1)
                UNION ALL
                ( SELECT sp.price,
                    sp.price_date,
                    'recorded_sample'::text AS price_source,
                    2 AS priority
                   FROM pricematch.sample_prices sp
                  WHERE (sp.listing_id = l.listing_id)
                  ORDER BY sp.price_date DESC
                 LIMIT 1)) candidate
          ORDER BY candidate.price_date DESC, candidate.priority
         LIMIT 1) p ON (true));


--
-- Name: mv_combined_latest_prices; Type: MATERIALIZED VIEW; Schema: pricematch; Owner: -
--

CREATE MATERIALIZED VIEW pricematch.mv_combined_latest_prices AS
 SELECT listing_id,
    product_id,
    listing_key,
    retailer_product_id,
    raw_product_id,
    source_id,
    retailer_id,
    retailer_name,
    retailer_website,
    raw_category,
    coicop_code,
    title,
    product_url,
    image_url,
    item_condition,
    currency,
    in_stock,
    availability_checked_at,
    last_seen_at,
    brand,
    model_code,
    family,
    retailer_category,
    color,
    color_group,
    storage_gb,
    ram_gb,
    screen_size_in,
    capacity,
    processor,
    connectivity,
    description,
    is_bundle,
    quality_status,
    quality_reason,
    attributes,
    latest_price,
    price_date,
    price_age_days,
    price_source
   FROM pricematch.v_combined_latest_prices
  WITH NO DATA;


--
-- Name: price_alerts; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.price_alerts (
    id bigint NOT NULL,
    user_id uuid NOT NULL,
    product_id bigint NOT NULL,
    listing_id bigint,
    target_price numeric(12,2) NOT NULL,
    currency character(3) DEFAULT 'TRY'::bpchar NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    last_triggered_at timestamp with time zone,
    CONSTRAINT price_alerts_target_price_check CHECK ((target_price > (0)::numeric))
);


--
-- Name: price_alerts_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.price_alerts ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.price_alerts_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: product_canonical_map; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.product_canonical_map (
    original_product_id bigint NOT NULL,
    canonical_product_id bigint NOT NULL,
    matching_run_id bigint NOT NULL,
    identity_key text NOT NULL,
    method text NOT NULL,
    original_category_id bigint,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT product_canonical_map_check CHECK ((original_product_id <> canonical_product_id)),
    CONSTRAINT product_canonical_map_identity_key_check CHECK ((length(TRIM(BOTH FROM identity_key)) > 0))
);


--
-- Name: products; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.products (
    id bigint NOT NULL,
    name text NOT NULL,
    brand text,
    model text,
    variant text,
    barcode text,
    category_code character(2),
    specifications jsonb DEFAULT '{}'::jsonb NOT NULL,
    image_url text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    category_id bigint,
    CONSTRAINT products_category_code_check CHECK ((category_code ~ '^(0[1-9]|1[0-3])$'::text)),
    CONSTRAINT products_name_check CHECK ((btrim(name) <> ''::text)),
    CONSTRAINT products_specifications_check CHECK ((jsonb_typeof(specifications) = 'object'::text))
);


--
-- Name: products_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.products ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.products_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: service_comparison_staging; Type: TABLE; Schema: pricematch; Owner: -
--

CREATE TABLE pricematch.service_comparison_staging (
    id bigint NOT NULL,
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
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT service_comparison_staging_source_record_check CHECK ((jsonb_typeof(source_record) = 'object'::text))
);


--
-- Name: service_comparison_staging_id_seq; Type: SEQUENCE; Schema: pricematch; Owner: -
--

ALTER TABLE pricematch.service_comparison_staging ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME pricematch.service_comparison_staging_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: v_canonical_products; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_canonical_products AS
 SELECT id,
    name,
    brand,
    model,
    variant,
    barcode,
    category_code,
    specifications,
    image_url,
    created_at,
    updated_at,
    category_id
   FROM pricematch.products p
  WHERE (NOT (EXISTS ( SELECT 1
           FROM pricematch.product_canonical_map m
          WHERE (m.original_product_id = p.id))));


--
-- Name: v_category_descendants; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_category_descendants AS
 WITH RECURSIVE hierarchy AS (
         SELECT categories.id AS ancestor_id,
            categories.id AS descendant_id,
            0 AS depth,
            ARRAY[categories.id] AS path
           FROM pricematch.categories
        UNION ALL
         SELECT h.ancestor_id,
            c.id,
            (h.depth + 1),
            (h.path || c.id)
           FROM (hierarchy h
             JOIN pricematch.categories c ON ((c.parent_id = h.descendant_id)))
          WHERE (NOT (c.id = ANY (h.path)))
        )
 SELECT ancestor_id,
    descendant_id,
    depth
   FROM hierarchy;


--
-- Name: v_price_history; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_price_history AS
 SELECT l.id AS listing_id,
    l.product_id,
    l.raw_product_id,
    rp.category,
    p.price_date,
    p.price,
    l.currency
   FROM ((pricematch.listings l
     JOIN public.raw_products rp ON (((rp.id = l.raw_product_id) AND (rp.source_id = l.source_id) AND ((rp.category)::text = lpad(((l.raw_product_id / '10000000000'::bigint))::text, 2, '0'::text)))))
     JOIN public.raw_prices p ON (((p.raw_product_id = rp.id) AND (p.category = rp.category))));


--
-- Name: v_combined_price_history; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_combined_price_history AS
 SELECT h.listing_id,
    h.product_id,
    h.raw_product_id,
    h.category,
    h.price_date,
    h.price,
    h.currency,
    'shared_inflation'::text AS price_source
   FROM pricematch.v_price_history h
UNION ALL
 SELECT l.id AS listing_id,
    l.product_id,
    l.raw_product_id,
    NULL::character(2) AS category,
    s.price_date,
    s.price,
    s.currency,
    'recorded_sample'::text AS price_source
   FROM (pricematch.sample_prices s
     JOIN pricematch.listings l ON ((l.id = s.listing_id)))
  WHERE (NOT (EXISTS ( SELECT 1
           FROM pricematch.v_price_history h
          WHERE ((h.listing_id = s.listing_id) AND (h.price_date = s.price_date)))));


--
-- Name: v_financial_services; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_financial_services AS
 SELECT c.id AS service_id,
    c.retailer_id,
    r.name AS provider_name,
    c.original_name,
    COALESCE(NULLIF(TRIM(BOTH FROM c.standardized_name), ''::text), c.original_name) AS service_name,
    NULLIF((c.source_record ->> 'model'::text), ''::text) AS card_name,
    (c.source_record ->> 'store_category'::text) AS service_type,
    (c.source_record ->> 'variant'::text) AS service_variant,
        CASE
            WHEN ((c.source_record ->> 'store_category'::text) = 'Annual club membership fee'::text) THEN 'club_membership_fee'::text
            ELSE 'annual_card_fee'::text
        END AS fee_type,
        CASE
            WHEN ((c.source_record ->> 'variant'::text) ~~* 'Asıl Kart%'::text) THEN 'primary'::text
            WHEN ((c.source_record ->> 'variant'::text) ~~* 'Ek Kart%'::text) THEN 'supplementary'::text
            ELSE 'not_applicable'::text
        END AS card_role,
        CASE
            WHEN ((c.source_record ->> 'variant'::text) ~~* '%İlk Yıldan Sonra%'::text) THEN 'subsequent_years'::text
            WHEN ((c.source_record ->> 'variant'::text) ~~* '%İlk Yıl%'::text) THEN 'first_year'::text
            ELSE 'unspecified'::text
        END AS fee_period,
        CASE
            WHEN ((c.source_record ->> 'store_category'::text) = 'Annual club membership fee'::text) THEN (147)::bigint
            ELSE (148)::bigint
        END AS category_id,
    c.quality_status,
    NULLIF((c.source_record ->> 'review_reason'::text), ''::text) AS review_reason,
        CASE
            WHEN ((c.source_record ->> 'review_reason'::text) ~~* '%closed to new applications%'::text) THEN 'closed'::text
            ELSE 'unknown'::text
        END AS application_status,
    NULLIF((c.source_record ->> 'product_url'::text), ''::text) AS product_url,
    c.dataset_version,
    c.source_file,
    c.record_key
   FROM (pricematch.catalog_staging c
     JOIN public.retailers r ON ((r.id = c.retailer_id)))
  WHERE ((c.linkage_status = 'not_applicable'::text) AND (c.retailer_id = ANY (ARRAY['akbank'::text, 'denizbank'::text, 'garantibbva'::text])) AND ((c.source_record ->> 'store_category'::text) = ANY (ARRAY['Annual Credit Card Membership Fee'::text, 'Asıl Kart Üyelik Ücreti (ilk yıldan sonra)'::text, 'İlk Yıl Asıl Kart Ücreti'::text, 'İlk Yıl Ek Kart Ücreti'::text, 'Ek Kart Üyelik Ücreti (ilk yıldan sonra)'::text, 'Annual card fee'::text, 'Annual club membership fee'::text])));


--
-- Name: v_financial_fee_history; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_financial_fee_history AS
 SELECT f.id AS observation_id,
    s.service_id,
    s.retailer_id,
    s.provider_name,
    f.observation_date,
    f.fee_amount,
        CASE
            WHEN (f.currency IS NOT NULL) THEN (f.currency)::text
            WHEN ((s.original_name ~* '(^|[^[:alnum:]])(TL|TRY)([^[:alnum:]]|$)'::text) AND (s.original_name !~* '(^|[^[:alnum:]])(USD|EUR|GBP)([^[:alnum:]]|$)'::text)) THEN 'TRY'::text
            ELSE NULL::text
        END AS currency,
        CASE
            WHEN (f.currency IS NOT NULL) THEN 'recorded_currency'::text
            WHEN ((s.original_name ~* '(^|[^[:alnum:]])(TL|TRY)([^[:alnum:]]|$)'::text) AND (s.original_name !~* '(^|[^[:alnum:]])(USD|EUR|GBP)([^[:alnum:]]|$)'::text)) THEN 'explicit_source_name'::text
            ELSE 'unknown'::text
        END AS currency_source,
    (f.fee_amount = (0)::numeric) AS is_zero_fee,
    f.source_file
   FROM (pricematch.finance_fee_staging f
     JOIN pricematch.v_financial_services s ON ((s.service_id = f.catalog_record_id)));


--
-- Name: v_financial_latest_fees; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_financial_latest_fees AS
 SELECT s.service_id,
    s.retailer_id,
    s.provider_name,
    s.original_name,
    s.service_name,
    s.card_name,
    s.service_type,
    s.service_variant,
    s.fee_type,
    s.card_role,
    s.fee_period,
    s.category_id,
    s.quality_status,
    s.review_reason,
    s.application_status,
    s.product_url,
    s.dataset_version,
    s.source_file,
    s.record_key,
    f.observation_id,
    f.observation_date,
    f.fee_amount,
    f.currency,
    f.currency_source,
    f.is_zero_fee,
    (CURRENT_DATE - f.observation_date) AS fee_age_days
   FROM (pricematch.v_financial_services s
     LEFT JOIN ( SELECT DISTINCT ON (h.service_id) h.observation_id,
            h.service_id,
            h.retailer_id,
            h.provider_name,
            h.observation_date,
            h.fee_amount,
            h.currency,
            h.currency_source,
            h.is_zero_fee,
            h.source_file
           FROM pricematch.v_financial_fee_history h
          ORDER BY h.service_id, h.observation_date DESC, h.observation_id DESC) f ON ((f.service_id = s.service_id)));


--
-- Name: v_financial_comparisons; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_financial_comparisons AS
 WITH latest_fees AS MATERIALIZED (
         SELECT v_financial_latest_fees.service_id,
            v_financial_latest_fees.retailer_id,
            v_financial_latest_fees.provider_name,
            v_financial_latest_fees.original_name,
            v_financial_latest_fees.service_name,
            v_financial_latest_fees.card_name,
            v_financial_latest_fees.service_type,
            v_financial_latest_fees.service_variant,
            v_financial_latest_fees.fee_type,
            v_financial_latest_fees.card_role,
            v_financial_latest_fees.fee_period,
            v_financial_latest_fees.category_id,
            v_financial_latest_fees.quality_status,
            v_financial_latest_fees.review_reason,
            v_financial_latest_fees.application_status,
            v_financial_latest_fees.product_url,
            v_financial_latest_fees.dataset_version,
            v_financial_latest_fees.source_file,
            v_financial_latest_fees.record_key,
            v_financial_latest_fees.observation_id,
            v_financial_latest_fees.observation_date,
            v_financial_latest_fees.fee_amount,
            v_financial_latest_fees.currency,
            v_financial_latest_fees.currency_source,
            v_financial_latest_fees.is_zero_fee,
            v_financial_latest_fees.fee_age_days
           FROM pricematch.v_financial_latest_fees
        )
 SELECT m.id AS comparison_id,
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
    (m.similarity_score / 100.0) AS normalized_similarity_score,
    m.decision,
    m.dataset_version,
    m.source_row_number,
    (((m.decision = 'comparable_service'::text) AND (a.quality_status = 'clean'::text) AND (b.quality_status = 'clean'::text) AND (a.fee_type = b.fee_type) AND (a.card_role = b.card_role) AND (a.card_role = ANY (ARRAY['primary'::text, 'supplementary'::text])) AND (a.fee_period = b.fee_period) AND (a.fee_period <> 'unspecified'::text) AND (a.currency IS NOT NULL) AND (a.currency = b.currency) AND (a.fee_amount = m.price_a) AND (b.fee_amount = m.price_b)) IS TRUE) AS passes_basic_fee_checks
   FROM (((pricematch.financial_comparison_links l
     JOIN pricematch.service_comparison_staging m ON ((m.id = l.comparison_id)))
     JOIN latest_fees a ON ((a.service_id = l.service_a_id)))
     JOIN latest_fees b ON ((b.service_id = l.service_b_id)));


--
-- Name: v_inflation_catalog; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_inflation_catalog AS
 SELECT r.id AS raw_product_id,
    r.category AS raw_category,
    r.source_id,
    s.retailer_id,
    rt.name AS retailer_name,
    r.product_name,
    r.product_key,
    r.variant_key,
    r.brand,
    r.pack_qty,
    r.pack_unit,
    r.coicop_code,
    r.category_number,
    r.sub_category_number,
    r.first_seen,
    r.last_seen,
    l.id AS listing_id,
    l.product_id,
    pm.catalog_item_id AS inflation_catalog_item_id,
    (pm.method)::text AS inflation_match_method,
    pm.confidence AS inflation_match_confidence,
        CASE
            WHEN (l.id IS NOT NULL) THEN 'core_linked'::text
            ELSE 'raw_only'::text
        END AS integration_status
   FROM ((((public.all_raw_products r
     LEFT JOIN public.all_sources s ON (((s.id = r.source_id) AND (s.server = r.server))))
     LEFT JOIN public.retailers rt ON ((rt.id = s.retailer_id)))
     LEFT JOIN pricematch.listings l ON (((l.raw_product_id = r.id) AND (l.source_id = r.source_id))))
     LEFT JOIN public.all_product_matches pm ON ((pm.raw_product_id = r.id)));


--
-- Name: v_inflation_category_map; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_inflation_category_map AS
 SELECT c.code AS coicop_code,
    m.category_id,
    m.matched_prefix
   FROM (public.coicop c
     JOIN LATERAL ( SELECT cm.category_id,
            cm.coicop_code AS matched_prefix
           FROM pricematch.category_mappings cm
          WHERE ((cm.source_id IS NULL) AND (cm.retailer_category IS NULL) AND (cm.coicop_code IS NOT NULL) AND (c.code ~~ (cm.coicop_code || '%'::text)))
          ORDER BY (length(cm.coicop_code)) DESC
         LIMIT 1) m ON (true))
  WHERE (NOT (EXISTS ( SELECT 1
           FROM pricematch.category_mappings cm
          WHERE ((cm.source_id IS NULL) AND (cm.retailer_category IS NULL) AND (cm.coicop_code = m.matched_prefix) AND (cm.category_id <> m.category_id)))));


--
-- Name: v_inflation_classified_catalog; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_inflation_classified_catalog AS
 SELECT r.raw_product_id,
    r.raw_category,
    r.source_id,
    r.retailer_id,
    r.retailer_name,
    r.product_name,
    r.product_key,
    r.variant_key,
    r.brand,
    r.pack_qty,
    r.pack_unit,
    r.coicop_code,
    r.category_number,
    r.sub_category_number,
    r.first_seen,
    r.last_seen,
    r.listing_id,
    r.product_id,
    r.inflation_catalog_item_id,
    r.inflation_match_method,
    r.inflation_match_confidence,
    r.integration_status,
    m.category_id,
    c.name AS category_name,
    c.slug AS category_slug,
    m.matched_prefix,
        CASE
            WHEN (m.category_id IS NOT NULL) THEN 'coicop_mapped'::text
            WHEN (r.coicop_code IS NULL) THEN 'missing_coicop'::text
            ELSE 'unmapped_coicop'::text
        END AS classification_status
   FROM ((pricematch.v_inflation_catalog r
     LEFT JOIN pricematch.v_inflation_category_map m ON ((m.coicop_code = r.coicop_code)))
     LEFT JOIN pricematch.categories c ON ((c.id = m.category_id)));


--
-- Name: v_inflation_category_summary; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_inflation_category_summary AS
 SELECT raw_category,
    category_id,
    category_name,
    category_slug,
    classification_status,
    count(*) AS records,
    count(*) FILTER (WHERE (integration_status = 'core_linked'::text)) AS linked_records,
    count(*) FILTER (WHERE (integration_status = 'raw_only'::text)) AS raw_only_records
   FROM pricematch.v_inflation_classified_catalog
  GROUP BY raw_category, category_id, category_name, category_slug, classification_status;


--
-- Name: v_inflation_coverage; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_inflation_coverage AS
 SELECT raw_category,
    source_id,
    retailer_id,
    retailer_name,
    count(*) AS raw_records,
    count(*) FILTER (WHERE (integration_status = 'core_linked'::text)) AS linked_records,
    count(*) FILTER (WHERE (integration_status = 'raw_only'::text)) AS unlinked_records,
    count(*) FILTER (WHERE (coicop_code IS NOT NULL)) AS classified_records,
    count(*) FILTER (WHERE (inflation_catalog_item_id IS NOT NULL)) AS inflation_matched_records,
    min(first_seen) AS earliest_seen,
    max(last_seen) AS latest_seen
   FROM pricematch.v_inflation_catalog
  GROUP BY raw_category, source_id, retailer_id, retailer_name;


--
-- Name: v_inflation_price_history; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_inflation_price_history AS
 SELECT raw_product_id,
    category AS raw_category,
    price_date,
    price
   FROM public.all_raw_prices;


--
-- Name: v_inflation_unlinked_catalog; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_inflation_unlinked_catalog AS
 SELECT raw_product_id,
    raw_category,
    source_id,
    retailer_id,
    retailer_name,
    product_name,
    product_key,
    variant_key,
    brand,
    pack_qty,
    pack_unit,
    coicop_code,
    category_number,
    sub_category_number,
    first_seen,
    last_seen,
    listing_id,
    product_id,
    inflation_catalog_item_id,
    inflation_match_method,
    inflation_match_confidence,
    integration_status
   FROM pricematch.v_inflation_catalog
  WHERE (integration_status = 'raw_only'::text);


--
-- Name: v_latest_prices; Type: VIEW; Schema: pricematch; Owner: -
--

CREATE VIEW pricematch.v_latest_prices AS
 SELECT l.listing_id,
    l.product_id,
    l.listing_key,
    l.retailer_product_id,
    l.raw_product_id,
    l.source_id,
    l.retailer_id,
    l.retailer_name,
    l.retailer_website,
    l.raw_category,
    l.coicop_code,
    l.title,
    l.product_url,
    l.image_url,
    l.item_condition,
    l.currency,
    l.in_stock,
    l.availability_checked_at,
    l.last_seen_at,
    l.brand,
    l.model_code,
    l.family,
    l.retailer_category,
    l.color,
    l.color_group,
    l.storage_gb,
    l.ram_gb,
    l.screen_size_in,
    l.capacity,
    l.processor,
    l.connectivity,
    l.description,
    l.is_bundle,
    l.quality_status,
    l.quality_reason,
    l.attributes,
    p.price AS latest_price,
    p.price_date,
    (CURRENT_DATE - p.price_date) AS price_age_days
   FROM (pricematch.v_listings l
     LEFT JOIN LATERAL ( SELECT raw_prices.price,
            raw_prices.price_date
           FROM public.raw_prices
          WHERE ((raw_prices.raw_product_id = l.raw_product_id) AND (raw_prices.category = l.raw_category))
          ORDER BY raw_prices.price_date DESC
         LIMIT 1) p ON (true));


--
-- Name: alert_events alert_events_alert_id_price_date_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.alert_events
    ADD CONSTRAINT alert_events_alert_id_price_date_key UNIQUE (alert_id, price_date);


--
-- Name: alert_events alert_events_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.alert_events
    ADD CONSTRAINT alert_events_pkey PRIMARY KEY (id);


--
-- Name: canonical_listing_audit canonical_listing_audit_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.canonical_listing_audit
    ADD CONSTRAINT canonical_listing_audit_pkey PRIMARY KEY (listing_id);


--
-- Name: catalog_staging catalog_staging_dataset_version_source_file_record_key_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.catalog_staging
    ADD CONSTRAINT catalog_staging_dataset_version_source_file_record_key_key UNIQUE (dataset_version, source_file, record_key);


--
-- Name: catalog_staging catalog_staging_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.catalog_staging
    ADD CONSTRAINT catalog_staging_pkey PRIMARY KEY (id);


--
-- Name: categories categories_parent_id_name_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.categories
    ADD CONSTRAINT categories_parent_id_name_key UNIQUE NULLS NOT DISTINCT (parent_id, name);


--
-- Name: categories categories_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.categories
    ADD CONSTRAINT categories_pkey PRIMARY KEY (id);


--
-- Name: categories categories_slug_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.categories
    ADD CONSTRAINT categories_slug_key UNIQUE (slug);


--
-- Name: category_mappings category_mappings_category_id_coicop_code_source_id_retaile_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.category_mappings
    ADD CONSTRAINT category_mappings_category_id_coicop_code_source_id_retaile_key UNIQUE NULLS NOT DISTINCT (category_id, coicop_code, source_id, retailer_category);


--
-- Name: category_mappings category_mappings_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.category_mappings
    ADD CONSTRAINT category_mappings_pkey PRIMARY KEY (id);


--
-- Name: comparison_pairs comparison_pairs_dataset_name_dataset_version_external_pair_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.comparison_pairs
    ADD CONSTRAINT comparison_pairs_dataset_name_dataset_version_external_pair_key UNIQUE (dataset_name, dataset_version, external_pair_id);


--
-- Name: comparison_pairs comparison_pairs_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.comparison_pairs
    ADD CONSTRAINT comparison_pairs_pkey PRIMARY KEY (id);


--
-- Name: favorites favorites_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.favorites
    ADD CONSTRAINT favorites_pkey PRIMARY KEY (user_id, product_id);


--
-- Name: finance_fee_staging finance_fee_staging_catalog_record_id_observation_date_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.finance_fee_staging
    ADD CONSTRAINT finance_fee_staging_catalog_record_id_observation_date_key UNIQUE (catalog_record_id, observation_date);


--
-- Name: finance_fee_staging finance_fee_staging_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.finance_fee_staging
    ADD CONSTRAINT finance_fee_staging_pkey PRIMARY KEY (id);


--
-- Name: financial_comparison_links financial_comparison_links_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.financial_comparison_links
    ADD CONSTRAINT financial_comparison_links_pkey PRIMARY KEY (comparison_id);


--
-- Name: listing_specs listing_specs_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.listing_specs
    ADD CONSTRAINT listing_specs_pkey PRIMARY KEY (listing_id);


--
-- Name: listings listings_id_product_unique; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.listings
    ADD CONSTRAINT listings_id_product_unique UNIQUE (id, product_id);


--
-- Name: listings listings_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.listings
    ADD CONSTRAINT listings_pkey PRIMARY KEY (id);


--
-- Name: listings listings_raw_product_unique; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.listings
    ADD CONSTRAINT listings_raw_product_unique UNIQUE (raw_product_id);


--
-- Name: listings listings_source_id_listing_key_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.listings
    ADD CONSTRAINT listings_source_id_listing_key_key UNIQUE (source_id, listing_key);


--
-- Name: match_reviews match_reviews_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.match_reviews
    ADD CONSTRAINT match_reviews_pkey PRIMARY KEY (id);


--
-- Name: matching_predictions matching_predictions_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.matching_predictions
    ADD CONSTRAINT matching_predictions_pkey PRIMARY KEY (id);


--
-- Name: matching_runs matching_runs_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.matching_runs
    ADD CONSTRAINT matching_runs_pkey PRIMARY KEY (id);


--
-- Name: price_alerts price_alerts_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.price_alerts
    ADD CONSTRAINT price_alerts_pkey PRIMARY KEY (id);


--
-- Name: product_canonical_map product_canonical_map_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.product_canonical_map
    ADD CONSTRAINT product_canonical_map_pkey PRIMARY KEY (original_product_id);


--
-- Name: products products_barcode_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.products
    ADD CONSTRAINT products_barcode_key UNIQUE (barcode);


--
-- Name: products products_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.products
    ADD CONSTRAINT products_pkey PRIMARY KEY (id);


--
-- Name: retailer_mappings retailer_mappings_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.retailer_mappings
    ADD CONSTRAINT retailer_mappings_pkey PRIMARY KEY (source_id);


--
-- Name: sample_prices sample_prices_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.sample_prices
    ADD CONSTRAINT sample_prices_pkey PRIMARY KEY (listing_id, price_date);


--
-- Name: service_comparison_staging service_comparison_staging_dataset_version_source_file_sour_key; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.service_comparison_staging
    ADD CONSTRAINT service_comparison_staging_dataset_version_source_file_sour_key UNIQUE (dataset_version, source_file, source_row_number);


--
-- Name: service_comparison_staging service_comparison_staging_pkey; Type: CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.service_comparison_staging
    ADD CONSTRAINT service_comparison_staging_pkey PRIMARY KEY (id);


--
-- Name: catalog_staging_linkage_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX catalog_staging_linkage_idx ON pricematch.catalog_staging USING btree (linkage_status);


--
-- Name: catalog_staging_retailer_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX catalog_staging_retailer_idx ON pricematch.catalog_staging USING btree (retailer_id);


--
-- Name: categories_parent_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX categories_parent_idx ON pricematch.categories USING btree (parent_id);


--
-- Name: category_mappings_coicop_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX category_mappings_coicop_idx ON pricematch.category_mappings USING btree (coicop_code);


--
-- Name: category_mappings_source_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX category_mappings_source_idx ON pricematch.category_mappings USING btree (source_id, retailer_category);


--
-- Name: comparison_pairs_a_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX comparison_pairs_a_idx ON pricematch.comparison_pairs USING btree (listing_a_id);


--
-- Name: comparison_pairs_b_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX comparison_pairs_b_idx ON pricematch.comparison_pairs USING btree (listing_b_id);


--
-- Name: favorites_product_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX favorites_product_idx ON pricematch.favorites USING btree (product_id);


--
-- Name: idx_canonical_map_target; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX idx_canonical_map_target ON pricematch.product_canonical_map USING btree (canonical_product_id);


--
-- Name: idx_financial_links_a; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX idx_financial_links_a ON pricematch.financial_comparison_links USING btree (service_a_id);


--
-- Name: idx_financial_links_b; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX idx_financial_links_b ON pricematch.financial_comparison_links USING btree (service_b_id);


--
-- Name: listing_specs_attributes_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX listing_specs_attributes_idx ON pricematch.listing_specs USING gin (attributes);


--
-- Name: listing_specs_matching_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX listing_specs_matching_idx ON pricematch.listing_specs USING btree (brand, family, storage_gb, color);


--
-- Name: listing_specs_model_code_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX listing_specs_model_code_idx ON pricematch.listing_specs USING btree (model_code) WHERE (model_code IS NOT NULL);


--
-- Name: listings_product_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX listings_product_idx ON pricematch.listings USING btree (product_id);


--
-- Name: listings_retailer_product_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX listings_retailer_product_idx ON pricematch.listings USING btree (source_id, retailer_product_id);


--
-- Name: match_reviews_pending_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX match_reviews_pending_idx ON pricematch.match_reviews USING btree (status, created_at);


--
-- Name: match_reviews_prediction_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX match_reviews_prediction_idx ON pricematch.match_reviews USING btree (prediction_id);


--
-- Name: match_reviews_reviewed_by_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX match_reviews_reviewed_by_idx ON pricematch.match_reviews USING btree (reviewed_by);


--
-- Name: matching_predictions_a_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX matching_predictions_a_idx ON pricematch.matching_predictions USING btree (listing_a_id);


--
-- Name: matching_predictions_b_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX matching_predictions_b_idx ON pricematch.matching_predictions USING btree (listing_b_id);


--
-- Name: matching_predictions_pair_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE UNIQUE INDEX matching_predictions_pair_idx ON pricematch.matching_predictions USING btree (run_id, LEAST(listing_a_id, listing_b_id), GREATEST(listing_a_id, listing_b_id));


--
-- Name: matching_predictions_reference_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX matching_predictions_reference_idx ON pricematch.matching_predictions USING btree (comparison_pair_id);


--
-- Name: matching_predictions_review_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX matching_predictions_review_idx ON pricematch.matching_predictions USING btree (run_id, decision);


--
-- Name: mv_latest_prices_listing_uidx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE UNIQUE INDEX mv_latest_prices_listing_uidx ON pricematch.mv_combined_latest_prices USING btree (listing_id);


--
-- Name: mv_latest_prices_product_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX mv_latest_prices_product_idx ON pricematch.mv_combined_latest_prices USING btree (product_id);


--
-- Name: mv_latest_prices_product_price_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX mv_latest_prices_product_price_idx ON pricematch.mv_combined_latest_prices USING btree (product_id, latest_price);


--
-- Name: mv_latest_prices_retailer_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX mv_latest_prices_retailer_idx ON pricematch.mv_combined_latest_prices USING btree (retailer_id);


--
-- Name: price_alerts_active_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX price_alerts_active_idx ON pricematch.price_alerts USING btree (product_id, is_active) WHERE is_active;


--
-- Name: price_alerts_listing_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX price_alerts_listing_idx ON pricematch.price_alerts USING btree (listing_id);


--
-- Name: price_alerts_user_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX price_alerts_user_idx ON pricematch.price_alerts USING btree (user_id);


--
-- Name: products_category_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX products_category_idx ON pricematch.products USING btree (category_id);


--
-- Name: products_model_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX products_model_idx ON pricematch.products USING btree (brand, model);


--
-- Name: products_search_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX products_search_idx ON pricematch.products USING gin (to_tsvector('simple'::regconfig, name));


--
-- Name: sample_prices_date_idx; Type: INDEX; Schema: pricematch; Owner: -
--

CREATE INDEX sample_prices_date_idx ON pricematch.sample_prices USING btree (price_date);


--
-- Name: categories categories_cycle_check; Type: TRIGGER; Schema: pricematch; Owner: -
--

CREATE TRIGGER categories_cycle_check BEFORE INSERT OR UPDATE OF parent_id ON pricematch.categories FOR EACH ROW EXECUTE FUNCTION pricematch.check_category_cycle();


--
-- Name: matching_predictions matching_predictions_pair_check; Type: TRIGGER; Schema: pricematch; Owner: -
--

CREATE TRIGGER matching_predictions_pair_check BEFORE INSERT OR UPDATE ON pricematch.matching_predictions FOR EACH ROW EXECUTE FUNCTION pricematch.check_prediction_pair();


--
-- Name: alert_events alert_events_alert_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.alert_events
    ADD CONSTRAINT alert_events_alert_id_fkey FOREIGN KEY (alert_id) REFERENCES pricematch.price_alerts(id) ON DELETE CASCADE;


--
-- Name: canonical_listing_audit canonical_listing_audit_listing_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.canonical_listing_audit
    ADD CONSTRAINT canonical_listing_audit_listing_id_fkey FOREIGN KEY (listing_id) REFERENCES pricematch.listings(id);


--
-- Name: canonical_listing_audit canonical_listing_audit_matching_run_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.canonical_listing_audit
    ADD CONSTRAINT canonical_listing_audit_matching_run_id_fkey FOREIGN KEY (matching_run_id) REFERENCES pricematch.matching_runs(id);


--
-- Name: canonical_listing_audit canonical_listing_audit_original_category_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.canonical_listing_audit
    ADD CONSTRAINT canonical_listing_audit_original_category_id_fkey FOREIGN KEY (original_category_id) REFERENCES pricematch.categories(id);


--
-- Name: canonical_listing_audit canonical_listing_audit_original_product_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.canonical_listing_audit
    ADD CONSTRAINT canonical_listing_audit_original_product_id_fkey FOREIGN KEY (original_product_id) REFERENCES pricematch.products(id);


--
-- Name: categories categories_parent_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.categories
    ADD CONSTRAINT categories_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES pricematch.categories(id) ON DELETE RESTRICT;


--
-- Name: category_mappings category_mappings_category_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.category_mappings
    ADD CONSTRAINT category_mappings_category_id_fkey FOREIGN KEY (category_id) REFERENCES pricematch.categories(id) ON DELETE CASCADE;


--
-- Name: comparison_pairs comparison_pairs_listing_a_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.comparison_pairs
    ADD CONSTRAINT comparison_pairs_listing_a_id_fkey FOREIGN KEY (listing_a_id) REFERENCES pricematch.listings(id) ON DELETE RESTRICT;


--
-- Name: comparison_pairs comparison_pairs_listing_b_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.comparison_pairs
    ADD CONSTRAINT comparison_pairs_listing_b_id_fkey FOREIGN KEY (listing_b_id) REFERENCES pricematch.listings(id) ON DELETE RESTRICT;


--
-- Name: favorites favorites_product_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.favorites
    ADD CONSTRAINT favorites_product_id_fkey FOREIGN KEY (product_id) REFERENCES pricematch.products(id) ON DELETE CASCADE;


--
-- Name: favorites favorites_user_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.favorites
    ADD CONSTRAINT favorites_user_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: finance_fee_staging finance_fee_staging_catalog_record_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.finance_fee_staging
    ADD CONSTRAINT finance_fee_staging_catalog_record_id_fkey FOREIGN KEY (catalog_record_id) REFERENCES pricematch.catalog_staging(id) ON DELETE CASCADE;


--
-- Name: financial_comparison_links financial_comparison_links_comparison_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.financial_comparison_links
    ADD CONSTRAINT financial_comparison_links_comparison_id_fkey FOREIGN KEY (comparison_id) REFERENCES pricematch.service_comparison_staging(id) ON DELETE CASCADE;


--
-- Name: financial_comparison_links financial_comparison_links_service_a_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.financial_comparison_links
    ADD CONSTRAINT financial_comparison_links_service_a_id_fkey FOREIGN KEY (service_a_id) REFERENCES pricematch.catalog_staging(id) ON DELETE RESTRICT;


--
-- Name: financial_comparison_links financial_comparison_links_service_b_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.financial_comparison_links
    ADD CONSTRAINT financial_comparison_links_service_b_id_fkey FOREIGN KEY (service_b_id) REFERENCES pricematch.catalog_staging(id) ON DELETE RESTRICT;


--
-- Name: listing_specs listing_specs_listing_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.listing_specs
    ADD CONSTRAINT listing_specs_listing_id_fkey FOREIGN KEY (listing_id) REFERENCES pricematch.listings(id) ON DELETE CASCADE;


--
-- Name: listings listings_product_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.listings
    ADD CONSTRAINT listings_product_id_fkey FOREIGN KEY (product_id) REFERENCES pricematch.products(id) ON DELETE SET NULL;


--
-- Name: match_reviews match_reviews_listing_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.match_reviews
    ADD CONSTRAINT match_reviews_listing_id_fkey FOREIGN KEY (listing_id) REFERENCES pricematch.listings(id) ON DELETE CASCADE;


--
-- Name: match_reviews match_reviews_prediction_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.match_reviews
    ADD CONSTRAINT match_reviews_prediction_id_fkey FOREIGN KEY (prediction_id) REFERENCES pricematch.matching_predictions(id) ON DELETE SET NULL;


--
-- Name: match_reviews match_reviews_proposed_product_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.match_reviews
    ADD CONSTRAINT match_reviews_proposed_product_id_fkey FOREIGN KEY (proposed_product_id) REFERENCES pricematch.products(id) ON DELETE CASCADE;


--
-- Name: match_reviews match_reviews_user_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.match_reviews
    ADD CONSTRAINT match_reviews_user_fkey FOREIGN KEY (reviewed_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: matching_predictions matching_predictions_comparison_pair_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.matching_predictions
    ADD CONSTRAINT matching_predictions_comparison_pair_id_fkey FOREIGN KEY (comparison_pair_id) REFERENCES pricematch.comparison_pairs(id) ON DELETE RESTRICT;


--
-- Name: matching_predictions matching_predictions_listing_a_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.matching_predictions
    ADD CONSTRAINT matching_predictions_listing_a_id_fkey FOREIGN KEY (listing_a_id) REFERENCES pricematch.listings(id) ON DELETE RESTRICT;


--
-- Name: matching_predictions matching_predictions_listing_b_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.matching_predictions
    ADD CONSTRAINT matching_predictions_listing_b_id_fkey FOREIGN KEY (listing_b_id) REFERENCES pricematch.listings(id) ON DELETE RESTRICT;


--
-- Name: matching_predictions matching_predictions_run_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.matching_predictions
    ADD CONSTRAINT matching_predictions_run_id_fkey FOREIGN KEY (run_id) REFERENCES pricematch.matching_runs(id) ON DELETE CASCADE;


--
-- Name: price_alerts price_alerts_listing_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.price_alerts
    ADD CONSTRAINT price_alerts_listing_id_fkey FOREIGN KEY (listing_id) REFERENCES pricematch.listings(id) ON DELETE CASCADE;


--
-- Name: price_alerts price_alerts_listing_product_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.price_alerts
    ADD CONSTRAINT price_alerts_listing_product_fkey FOREIGN KEY (listing_id, product_id) REFERENCES pricematch.listings(id, product_id) ON DELETE CASCADE;


--
-- Name: price_alerts price_alerts_product_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.price_alerts
    ADD CONSTRAINT price_alerts_product_id_fkey FOREIGN KEY (product_id) REFERENCES pricematch.products(id) ON DELETE CASCADE;


--
-- Name: price_alerts price_alerts_user_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.price_alerts
    ADD CONSTRAINT price_alerts_user_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: product_canonical_map product_canonical_map_canonical_product_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.product_canonical_map
    ADD CONSTRAINT product_canonical_map_canonical_product_id_fkey FOREIGN KEY (canonical_product_id) REFERENCES pricematch.products(id) ON DELETE RESTRICT;


--
-- Name: product_canonical_map product_canonical_map_matching_run_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.product_canonical_map
    ADD CONSTRAINT product_canonical_map_matching_run_id_fkey FOREIGN KEY (matching_run_id) REFERENCES pricematch.matching_runs(id) ON DELETE RESTRICT;


--
-- Name: product_canonical_map product_canonical_map_original_category_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.product_canonical_map
    ADD CONSTRAINT product_canonical_map_original_category_id_fkey FOREIGN KEY (original_category_id) REFERENCES pricematch.categories(id);


--
-- Name: product_canonical_map product_canonical_map_original_product_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.product_canonical_map
    ADD CONSTRAINT product_canonical_map_original_product_id_fkey FOREIGN KEY (original_product_id) REFERENCES pricematch.products(id) ON DELETE RESTRICT;


--
-- Name: products products_category_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.products
    ADD CONSTRAINT products_category_id_fkey FOREIGN KEY (category_id) REFERENCES pricematch.categories(id) ON DELETE RESTRICT;


--
-- Name: sample_prices sample_prices_listing_id_fkey; Type: FK CONSTRAINT; Schema: pricematch; Owner: -
--

ALTER TABLE ONLY pricematch.sample_prices
    ADD CONSTRAINT sample_prices_listing_id_fkey FOREIGN KEY (listing_id) REFERENCES pricematch.listings(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict 17h4DhInSmRS7Y980fIjbzs91Rrbotp3GEfe3cvJp9oTxZyc5ZJp1MTwudvZePJ
