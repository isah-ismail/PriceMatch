# Week 6 Setup & Demonstration Rehearsal Runbook

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Milestone:** Week 6 — Integrated Prototype Setup, Pipeline Verification & Demo Rehearsal  
**Audience:** All 4 Teams & Course Instructor Review

---

## 1. Unified Environment Setup (Fixes DEF-20)

To run both the **Backend API** and the **Data / Matching pipeline** in one reproducible Python 3.12 virtual environment:

```powershell
cd "C:\Users\Lenovo\Desktop\cimri\PriceMatch"
py -3.12 -m venv .venv

# Install unified dependencies (includes FastAPI, SQLAlchemy, pandas, scikit-learn, RapidFuzz)
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt
& ".venv\Scripts\python.exe" -m pip install -r "Database & Backend Development Team\backend\requirements.txt"
```

---

## 2. Workaround Verification: Running Matching on Fresh `2026-11-29` Data

Until `DEF-16` (`data/clean` ➔ `data/tech/clean`) is permanently updated in `matching_rules.py`, pass `--data` explicitly to verify fresh `2026-11-29` tech specs/prices through the matcher:

```powershell
cd "C:\Users\Lenovo\Desktop\cimri\PriceMatch\Product Matching & Hierarchy Problem Team"
& "..\.venv\Scripts\python.exe" match_products.py --data "..\Data Collection & Processing Team\data\tech"
```

*(Note: While `--data` resolves the folder move (`DEF-16`), `observed_at` timestamps remain empty until `DEF-17` maps `date` ➔ `observed_at`.)*

---

## 3. Rehearsal Script for Live Team Demonstration

Follow this 4-step demonstration order during the Week 6 review:

### Step 1 — Fresh Data & Multi-Category Coverage (~1 min)
* **Show:** `Data Collection & Processing Team/data/` (`8` domains: `tech`, `grocery`, `cosmetics`, `construction`, `homegoods`, `hobby`, `health`, `pet`).
* **Highlight:** Open `data/tech/prices/beymen_prices_2026-11-29.csv` and `data/tech/clean/beymen_specs.csv` (`15,327` rows with unique `listing_id` and scraped product barcodes).

### Step 2 — Automated Integration & Boundary Proof (~1 min)
* **Run live in terminal:**
  ```powershell
  & ".venv\Scripts\python.exe" "Frontend & System Integration Team\Integration\smoke_test.py"
  ```
* **Explain:** Point out that Section 1 validates upstream data integrity and catches real interface drifts (`DEF-16`, `DEF-17`, `DEF-18`), while Section 2 passes **14/14 API E2E assertions** (search, 3-level categories, multi-offer `is_lowest`, three-valued `stock_status`, history, nullable URLs, favorites, alerts, 404 envelope).
* **Also show:** Backend `pytest` passing **31/31**.

### Step 3 — Live vs Local Full-Stack Website Walkthrough (~2 min)
* **Live Cimri Server Launch Check (7 Dec Milestone for Friday 11 Dec):**
  * Website URL (`README.md`): `87.248.157.147`
  * API URL (`deployment-config.js`): `http://185.254.28.195:8000/api/v1` (Swagger docs at `/docs`)
  * Verify against live backend using:
    ```powershell
    & ".venv\Scripts\python.exe" "Frontend & System Integration Team\Integration\smoke_test.py" --url http://185.254.28.195:8000 --v05
    ```
* **Local Repeatable Fallback (Zero External Dependency):**
  * Terminal 1 (Backend):
    ```powershell
    cd "Database & Backend Development Team\backend"
    & "..\..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
    ```
  * Terminal 2 (Frontend from `week4/frontend-api-integration`):
    ```powershell
    cd "Frontend & System Integration Team\frontend"
    python -m http.server 5500
    ```
  * Point `js/deployment-config.js` (locally, without committing) to `http://127.0.0.1:8000/api/v1` and demonstrate:
    1. **Homepage (`index.html`):** Live category tree + EN/TR/AR language switcher.
    2. **Search (`search.html`):** Query `"iPhone"`, 50-item pagination, and sort toggle (`price_asc` / `price_desc`).
    3. **Product Comparison (`product.html`):** Store offers ordered cheapest first, `LOWEST RECORDED` badge verified in both sort directions, three-state stock indicator, and Favorites toggle.

### Step 4 — Coordinated Fixes for Week 7 Exit (~1 min)
Present the 4 action items from `defects-week-6.md`:
1. **Team 2 & 3 (`DEF-16` / `DEF-17` / `DEF-18`):** Update default `data/clean` ➔ `data/tech/clean` + `date` ➔ `observed_at` fallback and regenerate fresh `2026-11-29` matches.
2. **Team 3 & 4 (`DEF-19`):** Reconcile `user_key` vs `user_id` UUID on `/favorites` & `/alerts` before deploying `shared-db-schema`.
3. **All Teams (`DEF-10`):** Merge `PR #16` ➔ `backend/shared-db-schema` ➔ `week4/frontend-api-integration` onto `main` so Week 7 Quality & Evaluation runs on one unified codebase.
