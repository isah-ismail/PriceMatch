# Week 7 Master Defect & Bug Tracker (By Severity & Status)

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Date:** 18 December 2026 (Week 7 Milestone)  
**Purpose:** Track all active, newly discovered, partially resolved, and closed bugs prior to Week 8 Final Demonstration.

---

## 1. Open Bugs (Prioritized by Severity)

| Defect ID | Severity | Component / Layer | Summary | Current Status | Owner |
| :--- | :---: | :--- | :--- | :---: | :--- |
| **DEF-10** | **Critical** | Git Integration (`main` vs Branches) | Core live code remains split across unmerged branches: `PR #16` (`fatima/database-integration`), `backend/shared-db-schema`, and `week4/frontend-api-integration` (`f0e8a1a`). `main` does not yet hold one integrated build. | **OPEN** | All Teams |
| **DEF-16** | **Critical** | Legacy Matching & DB Importers | Legacy `matching_rules.py:159`, `import_week3.py:40`, `import_catalog.py:113`, and `import_extended_catalog.py:14` still point to `data/clean/` or `Archive/data` (`generic_matcher.py` already fixed to `data/<group>/clean`). | **OPEN** | Iftikhar & Fatima |
| **DEF-19** | **High** | Backend (`v0.5`) ↔ Frontend (`api.js`) | `/api/v1/favorites?user_key=...` fails with **HTTP `422`** live on `185.254.28.195:8000` (`search`, `product`, `favorites.html`) because the shared-schema server requires `user_id` UUID. | **OPEN (Confirmed Live)** | Yake, Fatima & Isah |
| **DEF-17** | **High** | Cleaning (`prices/`) ➔ Legacy `match_products.py` | Team 1 price CSVs use column `date`, while `match_products.py:102` reads `observed_at`, leaving observation timestamps blank. | **OPEN** | Iftikhar |
| **DEF-18** | **High** | Legacy Phone Matches | `data/results/product_matches.csv` still carries `2026-11-06` prices instead of `2026-12-13` (note: `generic_matcher.py` covers `676,979` current specs). | **OPEN** | Iftikhar & Poyraz |
| **DEF-21** | **High** | Git ➔ Live Server (`195`) | Server `195` receives data/schema updates out-of-band (7 Dec & 13 Dec live additions such as `Teknosa`) while Git `PR #16` has not been updated since 30 Nov. | **OPEN** | Fatima |
| **DEF-26** | **Medium** | Frontend CSS (`premium.css`, RTL) | **New Week 7 Regression:** In Arabic (`dir="rtl"`) mode, `#categoryPanel` overflows off the right viewport edge, clipping `تسوّق حسب الفئة` / `تصفح جميع الأقسام`, and brand text reverses to `MatchPrice`. | **NEW** | Isah |
| **DEF-24** | **Medium** | Frontend Copy (`i18n.js`) | `"2 teklif mağazadan 2 satıcı"` broken Turkish grammar and untranslated UI labels (`"01 / EXPLORE"`, `"02 / THE IDEA"`, `"PREVIEW"`, `"Back home ↗"`, `"Continue exploring ↗"`) remain in `tr`/`ar`. | **PARTIAL** | Isah & Ayşe |
| **DEF-13** | **Medium** | Backend / DB (`195` Perf) | Unfiltered `/api/v1/inflation/catalog` takes ~39s over `postgres_fdw`; requires materialized copy (`mv_inflation_catalog`). | **OPEN** | Fatima & Yake |
| **DEF-14** | **Medium** | Server Ops (`195` / `119`) | Automated MV refresh cron (**Alp**) and DB backup restoration / reboot auto-start drills remain unverified in docs. | **OPEN** | Alp & Fatima |
| **DEF-20** | **Medium** | Setup Environment (`.venv`) | Backend `.venv` lacks `pandas`, `rapidfuzz`, and `sklearn` unless root `requirements.txt` is installed alongside `backend/requirements.txt`. | **OPEN** | Ayşe (Documented) |
| **DEF-25** | **Low** | Frontend UI & Missing Chart | Hero floating `"Favorileriniz"` badge overlaps preview CTA (`862x698`), card buttons show double arrows, `<select>` vertical padding excessive, `/history` `<canvas>` chart absent. | **PARTIAL** | Isah |
| **DEF-15** | **Low** | Frontend (`product.js`) | `loadProduct()` makes redundant `GET /products/{id}` + `GET /products/{id}/offers` requests. | **OPEN** | Isah |

---

## 2. Verified Fixed & Closed Bugs (Week 6 ➔ Week 7)

| Defect ID | Original Severity | Summary | Fix Evidence & Regression Result | Status |
| :--- | :---: | :--- | :--- | :---: |
| **DEF-22** | **Critical** | Missing/null offer price (`price: null`) coerced to `₺0,00` and flagged cheapest (`id=37051`). | Fixed in `5dc5716` (`getValidPrice()`); verified live on `87.248.157.147/pages/product.html?id=37051`: shows `₺73.710,31` and sorts `"Fiyat bilgisi yok"` last in both orders. | **CLOSED** |
| **DEF-23** | **Medium** | Raw `recorded_sample` leaked on offer rows & broken `pt.com.tr` thumbnails. | Fixed in `ceff3bf` (metadata simplified); verified live that `recorded_sample` is gone and 49/50 page-1 `pt.com.tr` images loaded with HTTP `200`. | **CLOSED** |
| **DEF-12** | **High** | Hardcoded `119:8000` API URL & missing `stock_status` normalization. | Fixed on Frontend branch (`5084f7b` ➔ `185.254.28.195:8000`, `d12ead7`); verified working live on `87.248.157.147`. | **CLOSED (On Branch)** |
| **DEF-09** | **Blocker** | External API URL exposure on `195`. | Public API operational at `http://185.254.28.195:8000/api/v1`; HTTPS reverse proxy & SSH tunnel notes remain. | **MITIGATED LIVE** |
