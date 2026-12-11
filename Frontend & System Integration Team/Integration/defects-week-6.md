# Week 6 End-to-End Defect & Fix Coordination Tracker

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Date:** 11 December 2026 (Week 6 Milestone)  
**Status:** Active Coordination Tracker Across All 4 Teams  
**Sources Audited:** Commits `2a10429`..`11847d8` (`main`), `f6b28c7` (`week4/frontend-api-integration`), `PR #16` (`fatima/database-integration`), `backend/shared-db-schema`.

---

## 1. Status Updates on Week 5 Defects

| Issue ID | Original Severity | Summary | Week 6 Status | Evidence / Update (11 Dec 2026) |
| :--- | :--- | :--- | :---: | :--- |
| **DEF-09** | **Blocker** | Server `195` SSH tunnel & API external URL/port exposure. | **PARTIAL PROGRESS** | Frontend commit `5084f7b` (`deployment-config.js`) confirmed public API target `http://185.254.28.195:8000/api/v1` and root `README.md` updated live site URL to `87.248.157.147`. SSH tunneling & reverse-proxy HTTPS hardening remain to be verified against live server. |
| **DEF-10** | **Critical** | `main` vs 3 unmerged integration branches (`PR #16`, `shared-db-schema`, `frontend-api-integration`). | **STILL OPEN** | As of 11 Dec, all 3 branches remain unmerged to `main` while active commits continue (`f6b28c7` on Frontend, `11847d8` on `main`). |
| **DEF-11** | **High** | Identity contract split (`user_key` vs `user_id` UUID). | **ESCALATED (See DEF-19)** | Frontend now implements Favorites UI (`favorites.html`, `api.js`) using `user_key`, which conflicts with `v0.5.0` (`user_id` UUID). |
| **DEF-12** | **High** | Frontend `api.js` host (`119:8000` vs `195`) & `stock_status` normalization. | **RESOLVED ON BRANCH** | Fixed in commits `5084f7b` (`185.254.28.195:8000`), `5abb4c6`, and `d12ead7` (`stock_status` normalized). Pending merge to `main`. |
| **DEF-13** | Medium | Unfiltered `/api/v1/inflation/catalog` 39s query latency. | **OPEN** | Materialization for `v_inflation_classified_catalog` still pending on `shared-db-schema` / DB. |
| **DEF-14** | Medium | Auto-refresh cron (`Alp`) & DB backup restore test. | **OPEN** | Scheduled cron & restore drill remain pending verification. |
| **DEF-15** | Low | Duplicate `GET /products/{id}` + `GET /products/{id}/offers` calls in `product.js`. | **OPEN** | `product.js` still calls both endpoints, though commit `b1a539a` fixed cheapest-offer highlight across both sort orders. |

---

## 2. New Week 6 End-to-End Pipeline Defects Discovered

| Issue ID | Severity | Pipeline Boundary | Summary | Impact | Recommended Fix / Owner |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **DEF-16** | **Critical** | Cleaning ➔ Matching & DB Importers | Team 1 reorganized `data/clean/` & `data/prices/` into domain subdirectories (`data/tech/clean/`, `data/tech/prices/`, etc.) on 5 Dec (`2a10429`) and removed banking (`f27fdc5`), while `matching_rules.py:159`, `import_week3.py:40`, `import_catalog.py:113`, and `import_extended_catalog.py:14` still point to `data/clean/` or `Archive/data`. | Running default `match_products.py`, `import_week3.py`, or `import_catalog.py` fails immediately with `FileNotFoundError`. Fresh `2026-11-29` data is blocked from reaching Matching and DB. | Update default paths in `matching_rules.py` (`data/tech`) and update `import_catalog.py` / `import_week3.py` to support domain subdirectories (`tech`, `grocery`, `cosmetics`, etc.). (**Iftikhar & Fatima**) |
| **DEF-17** | **High** | Cleaning (`prices/`) ➔ Matching | `data/tech/prices/beymen_prices_2026-11-29.csv` stores the price date in column `date`, whereas `match_products.py:102` reads `price_row.get("observed_at", "")`. | `beymen_observed_at` and `pozitif_observed_at` are silently written as empty strings in `product_matches.csv`, breaking price freshness provenance. | Read `price_row.get("observed_at") or price_row.get("date")` in `match_products.py:load_offers()`. (**Iftikhar**) |
| **DEF-18** | **High** | Fresh Data ➔ Matching Output | `Product Matching/.../data/results/product_matches.csv` on `main` still contains `2026-11-06` prices (`beymen_prices_2026-11-06.csv`), even though `2026-11-29` fresh price files are committed in `data/tech/prices/`. | Website/DB consuming `product_matches.csv` displays 3-week-old price comparisons rather than fresh data. | Re-run matching (`match_products.py --data ".../data/tech"`) after fixing DEF-16/DEF-17 and commit updated `product_matches.csv`. (**Iftikhar & Poyraz**) |
| **DEF-19** | **High** | API (`v0.5.0`) ➔ Frontend (`f6b28c7`) | Frontend `api.js` (on `week4/frontend-api-integration`) implements `/favorites` using `user_key` and flags `user_id` 422 errors as legacy, whereas `backend/shared-db-schema` (`v0.5.0`) explicitly replaced `user_key` with `user_id` (UUID). | Merging `backend/shared-db-schema` and `week4/frontend-api-integration` together will break the Favorites page (`favorites.html`) in production with HTTP 422. | Align on one identity contract: either deploy an auth/UUID resolver endpoint for `user_id` or support `user_key` fallback in `v0.5.0`. (**Yake, Fatima & Isah**) |
| **DEF-20** | **Medium** | Setup / Environment (`.venv`) | Installing only `backend/requirements.txt` omits `pandas`, `rapidfuzz`, and `scikit-learn` needed by `build_price_sample.py` and `match_products.py`. | End-to-end local verification fails with `ModuleNotFoundError: No module named 'pandas'` when running Team 2 matcher scripts inside backend `.venv`. | Document unified installation using root `requirements.txt` in Week 6 setup guide (`ce6937e`). (**Ayşe**) |
| **DEF-21** | **High** | Git ➔ Live Server Sync (`195`) | Per 7 Dec WhatsApp coordination, Umut texted the 7 new category dataset paths to Fatima for Friday (11 Dec) server integration, yet `PR #16` (`fatima/database-integration`) has no commits after 30 Nov and still references `data/clean/*.csv` (`import_catalog.py`). | Risk of silent drift between what is running live on server `195` (`87.248.157.147` / `185.254.28.195:8000`) and what is reproducible in GitHub. | Ensure server-side import updates for the 7 new categories and updated paths are committed back to `PR #16` before merging to `main`. (**Fatima**) |

---

## 3. Week 6 Coordination Priority Matrix (Friday 11 Dec Launch)

```
    CRITICAL (Blocks Week 6 Objective: Real-Data Website Launch on Cimri Server)
    ├── DEF-16: Fix data/clean -> data/tech/clean path drift in Matching & DB Importers
    └── DEF-10: Merge PR #16 (DB) -> backend/shared-db-schema -> week4/frontend-api-integration

    HIGH (Data Freshness, Git-Server Sync & Live Feature Failures)
    ├── DEF-17: Fix 'date' vs 'observed_at' lookup in match_products.py
    ├── DEF-18: Re-generate product_matches.csv from 2026-11-29 fresh prices
    ├── DEF-19: Reconcile user_key vs user_id UUID on /favorites before v0.5.0 deploy
    └── DEF-21: Commit 7 Dec out-of-band server DB integration scripts back to PR #16

    MEDIUM (Performance, Setup & Ops)
    ├── DEF-20: Standardize single .venv setup using root requirements.txt
    ├── DEF-13: Materialize v_inflation_classified_catalog
    └── DEF-14: Verify MV refresh cron (Alp) & backup restore drill
```
