# Week 5 End-to-End Integration & Repeatable Demo Guide

**Author:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Milestone:** Week 5 — Connect Frontend/Backend, Search-to-Results Journey & Shared DB Readiness  
**Scope:** Repeatable local demo, Frontend ↔ Backend connection checklist, and server `195` transition plan.

---

## 1. Week 5 Integration Objectives

Per the 8-Week Execution Plan, Week 5 System Integration focuses on:
1. **Connect frontend/backend** across live search, filters, sorting, and product comparison pages.
2. **Test the search-to-results journey** (`index.html` ➔ `search.html` ➔ `product.html`).
3. **Prepare a repeatable demo** with verified automated smoke checks and unit tests.
4. **Replace mock data where possible** (auditing `week4/frontend-api-integration` branch alignment with Backend).
5. **Maintain one integrated build** (coordinating merge sequence across DB, Backend, and Frontend).

---

## 2. Quick Verification: Automated Week 5 Smoke Suite

Run the standalone integration test suite from repository root without needing external PostgreSQL credentials:

```powershell
cd "C:\Users\Lenovo\Desktop\cimri\PriceMatch"
& ".venv\Scripts\python.exe" "Frontend & System Integration Team\Integration\smoke_test.py"
```

What this verifies on `main` (`v0.2.0`):
* Health & OpenAPI Docs (`/health`, `/docs`)
* Catalog filter lists (`/categories`, `/brands`, `/retailers`)
* Search-to-Results journey + sorting (`?q=iPhone&sort=price_asc`)
* 3-level recursive category filtering
* Multi-offer comparison, cheapest eligible offer flag (`is_lowest`), and three-valued `stock_status`
* `in_stock_only=true` filtering (drops `out_of_stock` and `unknown`)
* Historical price observation series (`/history?days=30`)
* Nullable `product_url` serialization
* Favorites & Price Alerts CRUD + target trigger lifecycle
* Standard RFC-style error envelope (`404 not_found`)

When testing the **`v0.5.0` shared-schema** deployment on server `195` or `119`:
```powershell
python "Frontend & System Integration Team\Integration\smoke_test.py" --url http://<SERVER_HOST>:8000 --v05
```

---

## 3. Repeatable Local Full-Stack Demo (Frontend + Backend)

To demonstrate the connected Frontend + Backend end-to-end locally:

### Terminal 1 — Start Backend API (`http://127.0.0.1:8000`)
```powershell
cd "C:\Users\Lenovo\Desktop\cimri\PriceMatch\Database & Backend Development Team\backend"
& "..\..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
*(Ensure `.env` points to your PostgreSQL test DB, or use SQLite test runner for zero-DB verification.)*

### Terminal 2 — Serve Static Frontend (`http://127.0.0.1:5500`)
```powershell
cd "C:\Users\Lenovo\Desktop\cimri\PriceMatch\Frontend & System Integration Team\frontend"
python -m http.server 5500
```

> [!IMPORTANT]
> On the `origin/week4/frontend-api-integration` branch, `js/api.js` defaults `window.PRICE_MATCH_API_BASE` to `"http://87.248.157.119:8000/api/v1"`.
> * For local testing against Terminal 1, override in browser DevTools or config to `http://127.0.0.1:8000/api/v1`.
> * Once **Ata Özyeğin** exposes FastAPI on server `195` (DEF-09), update this default to server `195`'s public reverse-proxy URL before merging to `main`.

---

## 4. End-to-End Search-to-Results Demo Checklist

| Step | User Action (Frontend) | Expected API Call | Verified Behavior |
| :---: | :--- | :--- | :--- |
| **1** | Open `index.html`, click category dropdown | `GET /api/v1/categories` | Populates nested COICOP/product categories from API instead of hardcoded list. |
| **2** | Type `"iPhone"` and submit search | `GET /api/v1/products?q=iPhone&page=1&page_size=24&sort=relevance` | Renders `productGrid` cards with `lowest_price` (formatted in TRY), `offer_count`, and `retailer_count`. |
| **3** | Switch sort dropdown to *Price: Low to High* | `GET /api/v1/products?...&sort=price_asc` | Backend orders priced products ascending; unpriced products appear last. |
| **4** | Click `"Compare sellers →"` on a card | `GET /api/v1/products/{id}` | Loads `product.html?id=...`, displays product specs and seller offers sorted cheapest first. |
| **5** | Inspect offer badges & store links | Offer array (`is_lowest`, `in_stock`, `product_url`) | Cheapest eligible offer gets `"LOWEST RECORDED"` highlight; missing `product_url` hides broken button cleanly (DEF-05). |

---

## 5. Coordination Summary for Server `195` & Shared Schema Rollout

Following team messages on 29–30 November 2026:
1. **Server Access (Ata Özyeğin):** Open SSH tunneling on server `195` for Yake (`enf` / `pricematch`) and configure reverse proxy / port rules for FastAPI.
2. **Merge Order (`DEF-10`):** PR #16 (`fatima/database-integration`) ➔ `backend/shared-db-schema` (`v0.5.0`) ➔ `week4/frontend-api-integration`.
3. **Post-Merge Smoke Gate:** Run `smoke_test.py --url <LIVE_195_URL> --v05` and verify all 15 checks pass before Week 6.
