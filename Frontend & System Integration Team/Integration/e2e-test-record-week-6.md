# Week 6 End-to-End Test Execution Record

**Executed by:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Date:** 11 December 2026  
**Repository Commit (`main`):** `11847d8`  
**Environment:** Windows 11, Python 3.12.10 (`.venv`), In-process SQLite fixture + Static repository file checks

---

## 1. Automated Backend Unit & Integration Suite (`pytest`)

* **Command:**
  ```powershell
  & ".venv\Scripts\python.exe" -m pytest "Database & Backend Development Team\backend" -q
  ```
* **Scope:** `test_alerts.py`, `test_catalog.py`, `test_favorites.py`, `test_health.py`, `test_products.py` (in-memory SQLite backend fixture on `main` `v0.2.0`).
* **Result:** **31 passed, 0 failed** (`1.19s`).

---

## 2. Full-Pipeline Boundary & API Smoke Suite (`smoke_test.py`)

* **Command:**
  ```powershell
  & ".venv\Scripts\python.exe" "Frontend & System Integration Team\Integration\smoke_test.py"
  ```

### Section 1: Upstream Pipeline Boundaries (`Collection ➔ Cleaning ➔ Matching`)

| Check | Status | Observed Output | Notes / Linked Defect |
| :--- | :---: | :--- | :--- |
| **Multi-Domain Data Layout** | **PASS** | `8/8` domain folders present (`tech`, `grocery`, `cosmetics`, `construction`, `homegoods`, `hobby`, `health`, `pet`). | Dec 5–10 Team 1 expansion verified. |
| **Tech Clean Specs & `listing_id`** | **PASS** | `beymen_specs.csv` has `15,327` rows with unique non-empty `listing_id` values; `pozitif_specs.csv` present. | UTF-8 BOM parsing verified. |
| **Cleaning ➔ Matching/DB Path** | **WARN** | Latest price file is `beymen_prices_2026-11-29.csv`; `data/clean/` moved to `data/tech/clean/`. | **DEF-16:** `matching_rules.py:159`, `import_week3.py:40`, and `import_catalog.py:113` still default to `data/clean/`. |
| **Prices Date Column** | **WARN** | `beymen_prices_2026-11-29.csv` uses column `date`, while `match_products.py:102` reads `observed_at`. | **DEF-17:** Causes blank observation timestamps in `product_matches.csv`. |
| **Matching Output Freshness** | **WARN** | `product_matches.csv` contains `77` matched pairs, all referencing `beymen_prices_2026-11-06.csv`. | **DEF-18:** Fresh `2026-11-29` prices have not yet been propagated through matching. |

### Section 2: Backend & API End-to-End Journey

| # | Endpoint / Journey Check | Status | Observed Output |
| :---: | :--- | :---: | :--- |
| 1 | `GET /health` | **PASS** | `status=ok, db=ok` |
| 2 | `GET /docs` | **PASS** | Swagger UI accessible (`200`) |
| 3 | `GET /api/v1/categories` | **PASS** | `3` hierarchical categories returned |
| 4 | `GET /api/v1/brands` | **PASS** | `1` brand returned |
| 5 | `GET /api/v1/retailers` | **PASS** | `3` stores (`Beymen`, `Pozitif Teknoloji`, `Samsung`) |
| 6 | Search Journey (`?q=iPhone&sort=price_asc`) | **PASS** | `2` items returned, `total=2` |
| 7 | Recursive Category Filter (`category_id=1`) | **PASS** | `2` descendant products returned |
| 8 | Multi-Offer Product (`GET /api/v1/products/1`) | **PASS** | `3` offers, `stock_status=['out_of_stock', 'unknown', 'in_stock']`, cheapest eligible flagged (`is_lowest=True`) |
| 9 | Stock Filter (`in_stock_only=true`) | **PASS** | Only confirmed `in_stock` offer returned (`1`) |
| 10 | Price History (`GET /api/v1/products/1/history`) | **PASS** | `3` offer price series returned |
| 11 | Nullable `product_url` (`DEF-02/05`) | **PASS** | Offer with `product_url=None` serialized cleanly (`200`) |
| 12 | Favorites Lifecycle (`POST/GET/DELETE /api/v1/favorites`) | **PASS** | Created (`201`), retrieved (`200`), removed (`204`) using `user_key` |
| 13 | Price Alerts Lifecycle (`POST/PATCH/DELETE /api/v1/alerts`) | **PASS** | `triggered=True`, paused (`200`), deleted (`204`) |
| 14 | Error Envelope (`GET /api/v1/products/999999`) | **PASS** | HTTP `404`, `error.code='not_found'` |

* **API Summary:** **14 / 14 passed** | **Upstream Boundaries:** **3 warnings (`DEF-16`, `DEF-17`, `DEF-18`), 0 failures**.

---

## 3. Direct Interface Verification Notes (11 Dec 2026)

1. **Matcher Execution Check:** Importing `matching_rules` inside backend `.venv` failed with `ModuleNotFoundError: No module named 'pandas'` (`DEF-20`), confirming that Team 2 scripts require root `requirements.txt` dependencies in addition to `backend/requirements.txt`.
2. **Frontend Branch Audit (`origin/week4/frontend-api-integration` at `f6b28c7`):** Verified by code inspection that `deployment-config.js` sets `http://185.254.28.195:8000/api/v1`, `api.js` normalizes `stock_status`, `product.js` fixes `is_lowest` sort highlighting (`b1a539a`), and `favorites.html` uses `user_key` (creating conflict `DEF-19` with `backend/shared-db-schema`'s `user_id` UUID).
