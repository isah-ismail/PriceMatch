-- Run with psql in autocommit on database enf after reviewing
-- existing indexes. CREATE INDEX CONCURRENTLY cannot run inside a transaction.
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;

CREATE INDEX CONCURRENTLY IF NOT EXISTS mv_catalog_browse_name_trgm_idx
    ON pricematch.mv_catalog_browse USING gin (name public.gin_trgm_ops);

CREATE INDEX CONCURRENTLY IF NOT EXISTS mv_catalog_browse_brand_trgm_idx
    ON pricematch.mv_catalog_browse USING gin (brand public.gin_trgm_ops);

CREATE INDEX CONCURRENTLY IF NOT EXISTS mv_catalog_browse_model_trgm_idx
    ON pricematch.mv_catalog_browse USING gin (model public.gin_trgm_ops);

ANALYZE pricematch.mv_catalog_browse;
