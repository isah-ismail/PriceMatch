# Week 7 Regression Testing, Setup Verification & Quality Summary

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Date:** 18 December 2026 (Week 7 Milestone)  
**Baseline Audited:** `main` (`4eb0f11`), `origin/week4/frontend-api-integration` (`f0e8a1a`), live deployment (`http://87.248.157.147` ➔ `http://185.254.28.195:8000`)  
**Status:** Regression Executed — Major Live Fixes Verified, 2 Open Integration Blockers & 1 RTL Regression Tracked

---

## 1. Executive Summary

Per the Week 7 Execution Plan (*Testing, Quality & Evaluation*), System Integration executed full regression testing across the live web prototype, backend API, documented `.venv` setup, and refreshed Dec 13–14 upstream datasets/matchers.

**Key Verification Highlights:**
1. **Critical Live Fixes Verified (`DEF-22` & `DEF-23` CLOSED):** On `http://87.248.157.147/pages/product.html?id=37051`, missing offer prices (`"Fiyat bilgisi yok"`) no longer coerce to `₺0,00`; `Beymen` (`₺73.710,31`) is highlighted as `EN DÜŞÜK KAYITLI`, `"Fiyat bilgisi yok"` stays sorted last in both directions, raw `recorded_sample` is hidden, and 13 categories now render localized Turkish/Arabic labels with SVG icons.
2. **Fresh Data Reached Live Search:** Dec 13–14 retailer additions (`Teknosa` etc.) are live on `http://87.248.157.147` (`4,451` iPhone search results vs `4,045` on Dec 11), with clickable external `"Mağazaya Git"` links to `teknosa.com`, `pt.com.tr`, and `beymen.com`.
3. **Automated Backend & Regression Suites Green:** `pytest` passes **31/31** (`main`) and `smoke_test.py` passes **16/16** API regression assertions (plus `4/8` upstream PASS and `4` tracked environment/legacy WARN items).

---

## 2. Live Website Regression Results (`http://87.248.157.147`)

| Test Case / Defect ID | Pre-Fix State (11 Dec) | Regression Result (18 Dec) | Status |
| :--- | :--- | :--- | :---: |
| **`DEF-22`: Null price as `₺0,00` (`id=37051`)** | `Pozitif Teknoloji` (`null`) showed `₺0,00` & green `EN DÜŞÜK KAYITLI`. | Fixed live via `getValidPrice()` (`5dc5716`): Summary shows `₺73.710,31`; `Fiyat bilgisi yok` sorts last in both `low` and `high`. | **CLOSED** |
| **`DEF-23`: Internal flag & `pt.com.tr` images** | Raw `recorded_sample` leaked; multiple `pt.com.tr` images returned `404`/`ORB`. | Fixed live (`ceff3bf`): `recorded_sample` & `Stok durumu bilinmiyor` removed from offer rows; 49/50 page-1 cards loaded `pt.com.tr` images with HTTP `200`. | **CLOSED** |
| **Category Menu Localization & SVG Icons** | Category names stayed English with emojis (`Browse all departments`). | Fixed live (`fc1931c`/`be91f4b`): 13 categories localized in TR/AR with SVG icons; `"Tüm kategorilere göz atın"` / `"تصفح جميع الأقسام"`. | **CLOSED** |
| **Search-to-Seller Journey (`"iPhone"`)** | `4,045` results (`81` pages). | Verified live: `4,451` results (`90` pages), sort `price_asc` (`₺65,70` first) & `price_desc` (`₺335.999,00` first), product `id=672734` links to `teknosa.com`. | **PASS** |
| **`DEF-19`: `/favorites` HTTP `422`** | Every page returned `422` (`user_key` vs `user_id`). | **Still failing live** on `185.254.28.195:8000` across `search`, `product`, and `favorites.html`. | **OPEN** |
| **`DEF-24`: Turkish i18n copy & strings** | `"2 teklif mağazadan 2 satıcı"`, `"01 / EXPLORE"`, `"Back home ↗"`, `"Continue exploring ↗"`. | Partially fixed (`Browse all departments` fixed); remaining phrases still broken/untranslated. | **PARTIAL** |
| **`DEF-25`: Hero overlap & `<canvas>` chart** | Hero badge overlapped CTA; no history chart. | Still open on `87.248.157.147`. | **OPEN** |
| **`DEF-26` (NEW): Arabic RTL `#categoryPanel` Clip** | Not tested in RTL dropdown state on 11 Dec. | In `ar` (`dir="rtl"`), `#categoryPanel` overflows right edge, clipping `تسوّق حسب الفئة` / `تصفح جميع الأقسام`, and logo renders `MatchPrice`. | **NEW** |

---

## 3. Documented Setup & Automated Verification (`confirm documented setup works`)

- **Environment:** Windows 11, Python `3.12.10` (`.venv`), `pytest 9.2.0`.
- **Backend Unit & API Tests:**
  - Command: `& ".venv\Scripts\python.exe" -m pytest "Database & Backend Development Team\backend" -q`
  - Result: **31 passed, 0 failed** (`1.28s`).
- **System Integration Regression Runner (`smoke_test.py`):**
  - Command: `& ".venv\Scripts\python.exe" "Frontend & System Integration Team\Integration\smoke_test.py"`
  - API Suite Result: **16 / 16 PASS** (including Week 7 edge cases: empty search query returning `items: []`, `min_price > max_price` returning `422 validation_error`, 3-level recursive category filtering, 3-valued stock filter, history, nullable URL, favorites/alerts, and 404 envelope).
  - Setup Parity Check (`DEF-20`): Active backend `.venv` still omits `pandas`, `rapidfuzz`, and `sklearn` (fixed by installing root `requirements.txt`).

---

## 4. Cross-Team Quality & Matching Evidence Summary

- **Team 1 Data Quality (`Data Collection & Processing Team/data/reports/format_check.csv`):**
  - **86** shop datasets audited across all **8** category domains (`construction`, `cosmetics`, `grocery`, `health`, `hobby`, `homegoods`, `pet`, `tech`) with price snapshots dated **`2026-12-11` / `2026-12-13`**.
  - Added `Teknosa`, `MediaMarkt`, and `Pazarama` to `tech`, plus +228k backfilled URLs and +31k images (`30ddb0e`..`4eb0f11`).
- **Team 2 Generic Matcher (`Product Matching & Hierarchy Problem Team/data/results/generic/matching_run.json`):**
  - Algorithm `generic-v2` (paired with `ml-week5-v3`) processed **676,979** listings across all 8 domains (`236` duplicate listings skipped).
  - Produced **36,066 canonical product groups** covering **92,597** grouped listings (`43,829` barcode same, `1,506` tech model code same, `11,196` ML/RapidFuzz name same), proving broad cross-store scalability beyond the initial 77 legacy iPhone pairs.
- **Note on Legacy Interfaces (`DEF-16`, `DEF-17`, `DEF-18`):** While `generic_matcher.py` reads `data/<group>/clean/<shop>_specs.csv` properly, legacy `matching_rules.py:159` and DB importers (`import_week3.py:40`, `import_catalog.py:113`) still reference `data/clean/`.
