# Week 6 End-to-End Integration Audit (`Collection ➔ Cleaning ➔ Matching ➔ DB ➔ API ➔ Frontend`)

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Date:** 11 December 2026 (Week 6 Milestone)  
**Baseline Audited:** `main` at commit `11847d8`, `origin/week4/frontend-api-integration` at `f6b28c7`, `origin/fatima/database-integration` (PR #16), `origin/backend/shared-db-schema`  
**Status:** Audit Completed — Upstream Refactor Path Breaks & Auth Contract Conflict Identified

---

## 1. Executive Summary

Week 6 focuses on verifying that **fresh data travels end-to-end from collection through cleaning, matching, database, API, and frontend**.

Between 5 December and 11 December 2026:
- **Team Coordination (WhatsApp 7 Dec):** Umut announced the milestone requirement to **deliver a website working with real data by Friday (11 Dec)** on the server reserved for Cimri, covering the expanded tech catalog + 7 additional categories. Fatima confirmed database infrastructure readiness (`195`) and requested dataset paths to integrate them directly for Friday.
- **Team 1 (Data Collection & Processing)** dramatically expanded coverage from 3 stores to **8 domain directories** (`tech`, `grocery`, `cosmetics`, `construction`, `homegoods`, `hobby`, `health`, `pet`), shipped fresh **`2026-11-29`** prices across tech stores (`Beymen`, `Pozitif`, `Samsung`, `D&R`, `Huawei`, `Vatan`, `Xiaomi`), added `price_match/build_price_sample.py`, and scraped barcodes for 20+ stores.
- **Team 2 (Product Matching)** updated `train_model.py` (`11847d8`) and merged `main` into `iftikhar/week4-5-matching` (`63b61fe`).
- **Team 4 (Frontend)** redesigned the UI into a **Premium Editorial Marketplace** (`62bc852`..`f6b28c7` on `origin/week4/frontend-api-integration`), added **EN/TR/AR translations** (`i18n.js`), **50-item numbered pagination**, **Favorites UI** (`favorites.html`), **three-state stock normalization** (`d12ead7`), fixed cheapest-offer highlighting under reverse sorting (`b1a539a`), and configured the public API URL via `js/deployment-config.js` (`http://185.254.28.195:8000/api/v1`). Root `README.md` was updated to `Live site url: 87.248.157.147` (`d3267fd`), matching the dedicated Cimri web server.

**Critical Integration Finding:** Because Team 1 handed new dataset locations to Fatima out-of-band on 7 Dec while reorganizing `data/clean/` & `data/prices/` into domain subdirectories (`data/tech/clean/`, `data/tech/prices/`, etc.)—and because `PR #16` (`fatima/database-integration`), `backend/shared-db-schema`, and `week4/frontend-api-integration` remain on separate unmerged branches—**the Git `main` branch does not reflect the out-of-band server integration or the live Friday launch build.**

---

## 2. Stage-by-Stage Pipeline Traceability & Interface Audit

| Stage Boundary | Expected Contract | Observed State (11 Dec 2026) | Status | Root Cause / Finding |
| :--- | :--- | :--- | :---: | :--- |
| **1. Collection ➔ Cleaning** | Scrapers output UTF-8 BOM CSVs with unique `listing_id`, `model_code`, `barcode`, `quality_status`. | `data/tech/clean/beymen_specs.csv` (`15,327` rows), `data/tech/prices/*_2026-11-29.csv`, plus 7 non-tech category directories produced cleanly. | **PASS** | `build_price_sample.py` & store barcode scrapers updated through 10 Dec. |
| **2. Cleaning ➔ Matching** | `matching_rules.py` / `match_products.py` reads latest `*_specs.csv` & `*_prices_*.csv` and emits matched pairs with observation dates. | **Interface Break (DEF-16 & DEF-17):** Default path in `matching_rules.py:159` & `match_products.py:69` reads `data/clean/` & `data/prices/`, which moved to `data/tech/clean/` & `data/tech/prices/`. Price CSV column `date` does not match `match_products.py` lookup key `observed_at`. | **FAIL (Default) / WARN** | `product_matches.csv` on `main` still reflects `2026-11-06` prices with blank `observed_at` columns. Only works if `--data ".../data/tech"` is explicitly passed. |
| **3. Cleaning & Matching ➔ DB** | Importers ingest fresh specs/prices and confirmed canonical pairs into PostgreSQL. | **Interface Break (DEF-16 & DEF-10):** Both `import_week3.py` (`main`, line 40) and `import_catalog.py` (`PR #16`, line 113) read `data/clean/`. PR #16 (`fatima/database-integration`) remains unmerged. | **BLOCKED** | Importers require path updates to read `data/<domain>/clean/` and merge PR #16 into `main`. |
| **4. Database ➔ API** | FastAPI serves catalog, multi-offer sorting, history, favorites & alerts. | On `main` (`v0.2.0`), **31/31 pytest** and **14/14 smoke checks** pass on SQLite. On `backend/shared-db-schema` (`v0.5.0`), 46 tests target shared `enf/pricematch`. | **PASS (Split)** | `v0.5.0` branch not yet merged to `main`; `195` tunnel/proxy coordination ongoing. |
| **5. API ➔ Frontend** | Frontend consumes `/categories`, `/products`, `/offers`, `/favorites` cleanly. | **Contract Conflict (DEF-19 & DEF-10):** `week4/frontend-api-integration` (`f6b28c7`) targets `http://185.254.28.195:8000/api/v1` and sends `user_key` for `/favorites`, whereas `v0.5.0` (`shared-db-schema`) expects `user_id` UUID (returning `422`). Branch is unmerged. | **FAIL (If v0.5.0)** | Favorites UI works against `v0.2.0` (`main`) but breaks against `v0.5.0` (`shared-db-schema`) unless `user_key` / `user_id` is aligned. |

---

## 3. Exact Verification of Recent Cross-Team Updates (05–11 Dec 2026)

### A. Data Collection Refactor Details (Commits `2a10429`..`8b83511`)
- **Moved directories:** `data/clean/*` and `data/prices/*` moved under `data/tech/clean/` and `data/tech/prices/`.
- **7 New Domain Folders Added:** `construction/`, `cosmetics/`, `grocery/`, `health/`, `hobby/`, `homegoods/`, `pet/`.
- **Removed/Archived:** Banking folder removed from Team 1 (`f27fdc5`, banking stays on Team 2/3 financial flows); `İdeal` moved to `Archive/ideal/` (`bbd98d4`).
- **Python Environment Requirement:** `.venv` currently contains FastAPI/SQLAlchemy packages (`backend/requirements.txt`), whereas `matching_rules.py` and `build_price_sample.py` require `pandas`, `rapidfuzz`, `scikit-learn` (present in root `requirements.txt` added Nov 27).

### B. Frontend Branch Progress (`origin/week4/frontend-api-integration`, Dec 11)
- **Fixed in Week 6:**
  - `deployment-config.js` (`5084f7b`): Removed hardcoded `119:8000`, set `window.PRICE_MATCH_API_BASE = "http://185.254.28.195:8000/api/v1"`.
  - `api.js` (`d12ead7`): Now normalizes both `in_stock` and three-state `stock_status`.
  - `product.js` (`b1a539a`): Preserves `LOWEST RECORDED` badge highlight under both `low` and `high` sort orders.
  - `pages/favorites.html` + `js/favorites.js` + `js/i18n.js`: Added Favorites management and EN/TR/AR localization.
- **Remaining Risks on Branch:**
  - `js/favorites.js` / `js/api.js` assumes `user_key` (`v0.2.0` contract) and explicitly catches `user_id` `422` errors as "legacy". Meanwhile `backend/shared-db-schema` (`v0.5.0`) uses `user_id` UUID from `public.users`.
  - Branch has still not been merged into `main`.

---

## 4. Integration Fixes Required to Complete Week 6 Objective

To get fresh `2026-11-29`+ data flowing cleanly into the live site (`87.248.157.147` / `185.254.28.195:8000`):
1. **Path & Column Alignment (Team 1 + 2 + 3):**
   - Update `DATA_TEAM` default in `matching_rules.py` (`data` ➔ `data/tech`) and support `date` fallback in `match_products.py:load_offers()`.
   - Update `import_catalog.py` / `import_week3.py` to traverse `data/tech/clean` (and new category directories).
   - Re-run `match_products.py --data "../Data Collection & Processing Team/data/tech"` so `product_matches.csv` carries `2026-11-29` prices.
2. **Favorites Identity Alignment (Team 3 + 4):** Confirm whether `185.254.28.195:8000` serves `v0.2.0` (`user_key`) or `v0.5.0` (`user_id` UUID) and align `api.js` before merging.
3. **Coordinated Branch Merge (`DEF-10`):** Merge `PR #16 (DB)` ➔ `backend/shared-db-schema` ➔ `week4/frontend-api-integration` onto `main`, install root `requirements.txt` in `.venv`, and re-run `smoke_test.py`.
