# Week 5 Schema Consistency, Shared-DB Transition & End-to-End Audit

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Date:** 03 December 2026 (Week 5 Milestone)  
**Target Architecture:** Shared Inflation Database (`pricematch` schema on server `195`), Integrated Frontend/Backend MVP Build  
**Status:** Audit Completed — Branch Merge & Server Exposure Coordination Required

---

## 1. Executive Summary

Between 27 November and 30 November 2026, the PriceMatch architecture underwent a major structural expansion across Team 02, Team 03, and Team 04:
1. **Main Branch (`main`)**:
   - **Backend (`v0.2.0`, PR #15):** Added three-valued stock (`stock_status`), per-store `retailer_id` filtering, 3-level recursive categories, `favorites`, and `price_alerts` (31/31 tests passing).
   - **Matching (PR #19):** Added ML matching model (`matching_model.joblib`), category matching rules, and expanded food/cosmetics evaluation sets.
2. **Unmerged Integration Branches (Critical Week 5 Drift):**
   - **Database (`origin/fatima/database-integration`, PR #16):** Migrated to the shared distributed PostgreSQL database (`enf`, schema `pricematch` on server `195`, connected to `119`, `201`, `88` via `postgres_fdw`). Added 20 tables, 18 views, Migrations 003–021, materialized view `mv_combined_latest_prices`, `477` financial services, and `1,644,694` raw inflation records.
   - **Backend (`origin/backend/shared-db-schema`, `v0.5.0`):** Adapted FastAPI to read from `v_canonical_products` and `mv_combined_latest_prices`, exposed `/api/v1/financial/...` and `/api/v1/inflation/...`, and changed several API contract types (46/46 tests passing on branch).
   - **Frontend (`origin/week4/frontend-api-integration`):** Added `js/api.js` and replaced mock data on `search.html` and `product.html` with live API fetches, but remains unmerged and configured for `http://87.248.157.119:8000/api/v1`.

**Audit Outcome:** Every component has progressed substantially on its respective branch, **but `main` does not yet hold one integrated build**. Coordinated PR merging, contract reconciliation (`v0.2.0` vs `v0.5.0`), and server `195` exposure (via Ata Özyeğin) are the primary Week 5 integration priorities.

---

## 2. Database & Distributed Topology Audit (WhatsApp Updates 29–30 Nov)

According to Team 03 (Fatima) database deployment reports (`DATABASE_STATUS.md` & team chat 29–30 Nov):

| Infrastructure / Metric | Verified State (30 Nov 2026) | Integration Impact |
| :--- | :--- | :--- |
| **Primary DB Server** | Server `195` (`enf` DB, `pricematch` schema, PostgreSQL 16) | Backend must set `DB_SCHEMA=pricematch`; standalone `pricematch_db` is deprecated. |
| **Connected Servers (`FDW`)** | `195` (Cat 01, 03, 04), `119` (Cat 02, 06, 09–12), `201` (Cat 05, 13), `88` (Cat 07, 08) | All **13/13 COICOP categories** accessible (`1,644,694` raw records total). |
| **Automatic Ingestion** | Active on server `119` (`systemd` timer + `flock`, 02:30 & 09:30 TR time) | Both scheduled executions verified on 30 Nov. |
| **Latest Price View** | `mv_combined_latest_prices` (Migration 019–021, 29 MB, 35,349 listings) | Individual offer queries dropped from ~0.46s to `2.242 ms`; bulk list to ~0.8s. |
| **Canonical Products** | `35,287` visible canonical products (`56` canonical mappings / `105` audited smartphone listings) | Only smartphone groups are merged in DB so far; remaining categories await verified canonical mappings. |
| **Financial & Inflation** | `477` financial services, `52,232` financial comparisons, `1.64M` inflation records | Exposed on `backend/shared-db-schema` (`v0.5.0`), not yet on `main`. |
| **Network / Access Blocker** | SSH tunneling on `195` disabled; PostgreSQL not externally reachable | Yake cannot test local backend against `195`; team contacted **Ata Özyeğin** (30 Nov) for tunneling / reverse-proxy port rules. |

---

## 3. Contract Breaking Changes: `main` (`v0.2.0`) vs `shared-db-schema` (`v0.5.0`)

Because Frontend and Backend are evolving across branches, System Integration audited every contract difference before the Week 5 merge:

| Contract Field / Endpoint | Current `main` (`v0.2.0`) | Target `shared-db-schema` (`v0.5.0`) | Frontend Branch (`week4/frontend-api-integration`) Status | Action Needed |
| :--- | :--- | :--- | :--- | :--- |
| **`retailer.retailer_id`** | Integer (`1`, `2`, `3`) | String slug (`"beymen"`, `"pozitifteknoloji"`) | Normalizes dynamically, but UI filter params must expect string slugs. | Safe (Update tests) |
| **Brand Filter** | `?brand_id=1` (with `BrandRef.brand_id`) | `?brand=apple` (`{"name": "Apple"}`, no `brand_id`) | `search` currently doesn't pass `brand_id`; ready for `?brand=`. | Update contract & smoke test |
| **Offer `price`** | Non-null `Decimal` | **Nullable** (`null` when no observation yet) + `price_date`, `price_age_days`, `price_source` | `formatPrice(null)` renders `"Price unavailable"`; renders `price_date` & `price_source`. | Verified compatible |
| **Stock Field** | Both `in_stock` and `stock_status` (`in_stock` \| `out_of_stock` \| `unknown`) | Both `in_stock` and `stock_status` (`unknown` cannot be shown as in stock) | `components.js` still reads `offer.in_stock === true ? ... : offer.in_stock === false ? ... : "Availability unknown"` (does not check `stock_status` on search card). | Enhance search cards to display `stock_status` badge |
| **Favorites & Alerts Identity** | `user_key` (anonymous browser string, `max_length=64`) | `user_id` (**UUID** referencing `public.users`, returns `404` if unknown) | Not implemented in frontend UI yet; login coordination pending between Fatima & Isah. | **BREAKING:** Needs auth/UUID decision before UI rollout |
| **Product Detail Fetch** | `GET /products/{id}` already returns full `offers[]` | `GET /products/{id}` already returns canonical `offers[]` | `product.js` calls both `GET /products/{id}` and `GET /products/{id}/offers` via `Promise.all` (redundant request). | Optional cleanup in Week 5 |
| **Financial & Inflation APIs** | Not present on `main` | `/api/v1/financial/*` & `/api/v1/inflation/*` | No frontend views exist yet. | Add to Week 6 scope / optional smoke check |
| **API Host Target** | Local `http://127.0.0.1:8000/api/v1` | Planned deployment on server `195` | `api.js` defaults to `http://87.248.157.119:8000/api/v1` | Reconcile host URL (`119` vs `195`) once reverse proxy is open |

---

## 4. Recommended Week 5 Merge & Integration Sequence

To maintain **one integrated build** on `main` without breaking existing functionality:

1. **Step 1 — Infrastructure & DB Access (Blocking):** Coordinate with **Ata Özyeğin** on server `195` to enable SSH tunneling (for Yake's tests) and expose FastAPI behind reverse proxy / allowed port for the frontend.
2. **Step 2 — Database PR #16 (`fatima/database-integration`):** Review and merge PR #16 into `main` so migrations (`003`–`021`), `handover/pricematch_schema.sql`, and views match the deployed database on `195`.
3. **Step 3 — Backend Shared Schema (`backend/shared-db-schema`):** Merge `v0.5.0` into `main` immediately after PR #16; verify all 46 backend tests pass on SQLite and PostgreSQL.
4. **Step 4 — Frontend API Integration (`week4/frontend-api-integration`):** Merge into `main`, update `window.PRICE_MATCH_API_BASE` to the deployed `195` (or reverse-proxied) URL, and run the end-to-end **Search-to-Results** verification checklist.
