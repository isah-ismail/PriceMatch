# Week 5 Integration Defect, Blocker & Risk Tracker

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Date:** 03 December 2026 (Week 5 Milestone)  
**Status:** Active Tracking Across Infrastructure, Database, Backend, Matching & Frontend  
**Sources Reviewed:** Team WhatsApp updates (27–30 Nov 2026), PR #15, PR #16, PR #19, and active feature branches.

---

## 1. Status of Week 4 Defects

| Issue ID | Original Severity | Summary | Week 5 Status | Update Notes |
| :--- | :--- | :--- | :---: | :--- |
| **DEF-04** | Medium | Matching pairwise outputs vs canonical product grouping. | **PARTIAL / IN PROGRESS** | 56 canonical mappings (105 audited smartphone listings) are integrated into DB (`DATABASE_STATUS.md`). Other categories (cosmetics, food, cars, dorms, bikes) remain ungrouped. |
| **DEF-05** | High | Frontend graceful fallback for `product_url: null`. | **RESOLVED ON BRANCH** | Fixed in `origin/week4/frontend-api-integration` (`components.js` only creates `<a class="visit-store-button">` if `offer.product_url` is a valid `http/https` URL). **Pending merge to `main`.** |
| **DEF-06** | High | 1-to-1 listings create duplicate search cards. | **PARTIAL / IN PROGRESS** | `v_canonical_products` + `product_canonical_map` implemented on DB/Backend branches, but non-smartphone categories remain 1-to-1 until more match reviews are approved. |
| **DEF-07** | Medium | Sort parameter contract between Frontend and API. | **RESOLVED ON BRANCH** | `origin/week4/frontend-api-integration` maps `low` ➔ `price_asc` and `high` ➔ `price_desc` via backend API (`537c4c2`). **Pending merge to `main`.** |
| **DEF-08** | Medium | Scraper currency normalization (`419,90 ₺` vs float). | **MITIGATED IN PIPELINE** | Shared DB ingestion handles price normalization into numeric fields; null prices are preserved safely on `v0.5.0`. |

---

## 2. Active Week 5 Defects & Integration Blockers

| Issue ID | Severity | Component | Summary | Impact | Owner / Next Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **DEF-09** | **Blocker** | Infrastructure / Server `195` | SSH tunneling on server `195` is disabled and PostgreSQL (`enf`) is not externally reachable; FastAPI external port/reverse proxy rules are undefined. | Yake cannot run local backend tests against real `195` data, and Frontend cannot securely reach a deployed FastAPI API on `195`. | Coordinate with **Ata Özyeğin** (referred by Uraz on 30 Nov) to enable SSH tunneling and expose FastAPI via reverse proxy / allowed port. |
| **DEF-10** | **Critical** | Repository (`main` vs Branches) | Three core integration branches remain unmerged: `fatima/database-integration` (PR #16), `backend/shared-db-schema`, and `week4/frontend-api-integration`. | `main` still runs `v0.2.0` + mock-data frontend pages, violating Week 5 goal *"maintain one integrated build"*. | Review & merge in strict order: **PR #16 (DB) ➔ `backend/shared-db-schema` ➔ `week4/frontend-api-integration`**. |
| **DEF-11** | **High** | Backend (`v0.2` vs `v0.5`) & Frontend | Identity mismatch for Favorites & Price Alerts: `main` uses anonymous `user_key` (string), while `shared-db-schema` requires `user_id` (UUID referencing `public.users`). | Any frontend integration built against `user_key` will fail (`404`/`422`) once `shared-db-schema` is merged unless login/UUID resolution is ready. | Coordinate authentication / `user_id` retrieval flow between **Fatima** and **Isah** before building Favorites/Alerts UI. |
| **DEF-12** | **High** | Frontend (`js/api.js`) & Deployment | Frontend branch hardcodes default API base URL to `http://87.248.157.119:8000/api/v1`, whereas Backend is targeting server `195` (`enf` DB). Also `search` cards do not yet render `stock_status` badges. | Live frontend cannot reach backend on `195`, and `unknown` stock must never be presented as confirmed in-stock. | Update `window.PRICE_MATCH_API_BASE` to the agreed `195` endpoint after DEF-09; render explicit `stock_status` & `price_date` badges on product cards. |
| **DEF-13** | **Medium** | Database / Inflation View (`195`) | Unfiltered `GET /api/v1/inflation/catalog` takes **39 seconds** (22s count + external sort across `postgres_fdw` 1.66M records). | Risk of HTTP timeout and poor UX if exposed directly in the frontend without materialization. | Create materialized view for `v_inflation_classified_catalog` (with indexes on `product_name`, `raw_category`, `retailer_id`, `coicop_code`), matching Migration 019 pattern. (Fatima & Yake) |
| **DEF-14** | **Medium** | Database Ops & Automation (`195` / `119`) | Automatic refresh cron for `mv_combined_latest_prices` (Migration 020) and PostgreSQL reboot auto-start / backup restore drill remain unverified (`DATABASE_STATUS.md`). | Stale prices after twice-daily ingestion on `119` until materialized view refresh runs; recovery risk on server reboot. | Complete automatic refresh cron (**Alp**) and document verified restore/restart checks. |
| **DEF-15** | **Low** | Frontend (`js/product.js`) | `loadProduct()` makes duplicate API calls (`GET /products/{id}` + `GET /products/{id}/offers`), even though `GET /products/{id}` already returns full sorted `offers[]`. | Doubles API load on product page open; minor latency penalty. | Remove redundant `/offers` call in `product.js` during Week 5/6 polish. (Isah) |

---

## 3. Priority Triage Summary

```
    BLOCKER (Cannot deploy live E2E demo without this)
    └── DEF-09: Server 195 SSH tunnel & reverse proxy / port access (Ata Özyeğin)

    CRITICAL (Required for "One Integrated Build" on main)
    └── DEF-10: Merge PR #16 -> backend/shared-db-schema -> week4/frontend-api-integration

    HIGH (Breaking Contract & Live Connectivity)
    ├── DEF-11: Reconcile user_key vs user_id (UUID) for Favorites & Alerts
    └── DEF-12: Point Frontend API_BASE to server 195 + display stock_status / price_date

    MEDIUM / LOW (Performance & Hardening)
    ├── DEF-13: Materialize v_inflation_classified_catalog (39s -> <1s)
    ├── DEF-14: Verify mv_combined_latest_prices auto-refresh cron (Alp) & DB restore test
    └── DEF-15: Remove redundant /offers call on product page
```
