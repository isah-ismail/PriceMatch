# Week 8 Final Demonstration & Release Readiness Checklist

**Prepared by:** System Integration, Testing & Deployment (Ayşe Özmen)  
**Target Milestone:** Week 8 — Final Demonstration & Next-Phase Plan  
**Live Target URLs:** Website `http://87.248.157.147` | Backend API `http://185.254.28.195:8000/api/v1`

---

## 1. Pre-Demo Go / No-Go Engineering Checklist

| # | Gate Item | Owner | Verification Method | Status |
| :---: | :--- | :--- | :--- | :---: |
| **1** | **Merge All Branches to `main` (`DEF-10`, `DEF-21`)** | Fatima, Yake, Isah | Merge in order: updated `PR #16` ➔ `backend/shared-db-schema` ➔ `week4/frontend-api-integration` (`f0e8a1a`). Ensure `main` passes `pytest` cleanly. | [ ] Pending |
| **2** | **Fix `/favorites` 422 Identity Error (`DEF-19`)** | Yake, Fatima, Isah | Either resolve `user_id` UUID or accept `user_key` on `185.254.28.195:8000`; verify `/pages/favorites.html` returns HTTP `200` with zero `422` network calls. | [ ] Pending |
| **3** | **Verify Live API Smoke Gate (`smoke_test.py`)** | Ayşe | Run `python "Frontend & System Integration Team/Integration/smoke_test.py" --url http://185.254.28.195:8000 --v05` and confirm 100% pass. | [ ] Pending |
| **4** | **Turkish & Arabic UI Polish (`DEF-24`, `DEF-26`)** | Isah & Ayşe | Fix `"2 teklif mağazadan 2 satıcı"` ➔ `"2 satıcıdan 2 teklif"`, translate `"01 / EXPLORE"` / `"02 / THE IDEA"`, and fix Arabic RTL `#categoryPanel` right-edge clipping. | [ ] Pending |
| **5** | **Verify Fresh Data Pipeline Parity (`DEF-16`, `DEF-17`)** | Iftikhar & Fatima | Confirm `generic_matcher.py` (`36,066` canonical groups) is imported into DB and legacy paths (`matching_rules.py`, `import_catalog.py`) point to `data/tech/clean/`. | [ ] Pending |
| **6** | **Local Zero-Dependency Demo Backup Ready** | Ayşe | Run `pytest` (`31/31` pass) + `smoke_test.py` (`16/16` pass) locally before presentation as offline backup. | [x] Ready |

---

## 2. Live Demonstration Walkthrough (5-Minute Final Script)

1. **System Architecture & Pipeline Scale (~1 min):**
   - Present distributed 4-server database (`195`, `119`, `201`, `88` — 1.64M raw inflation records) and Team 1's 8-domain coverage (`86` shop datasets in `format_check.csv`, fresh Dec 13 prices).
   - Highlight Team 2's `generic-v2` matching evaluation (**36,066** canonical groups across **676,979** listings).
2. **Homepage & Multilingual Discovery (~1 min):**
   - Open `http://87.248.157.147`.
   - Open `Kategoriler` dropdown: show localized Turkish/Arabic category names and SVG icons across 13 COICOP categories.
3. **Search-to-Seller Comparison Flow (~1.5 min):**
   - Search `"iPhone"` (shows `4,451` live products, `50` per page, `90` pages).
   - Toggle sort (`Fiyat: Artan` / `Fiyat: Azalan`).
   - Open `product.html?id=37051` (`iPhone 16 128 GB Siyah`) to show **verified bug fix**: `Beymen` (`₺73.710,31`) is `EN DÜŞÜK KAYITLI`, while `Pozitif Teknoloji` (`Fiyat bilgisi yok`) sorts cleanly to the bottom.
   - Click `"Mağazaya Git"` on a live item (e.g., `Teknosa`, `Beymen`, or `Pozitif`) to verify working external store navigation.
4. **Testing & Quality Evidence (`smoke_test.py` & `pytest`) (~1 min):**
   - Show live terminal execution of `smoke_test.py` (`16/16` API checks + upstream boundary checks) and `pytest` (`31/31` pass).
5. **Known Limitations & Next-Phase Roadmap (~0.5 min):**
   - Summarize `defects-week-7.md` items for post-MVP hardening: full DB import of `generic-v2` matches, `/inflation/catalog` materialization (`DEF-13`), user authentication (`DEF-19`), and automated `/history` price charts (`DEF-25`).
