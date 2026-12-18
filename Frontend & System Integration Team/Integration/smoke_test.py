"""PriceMatch System Integration Smoke & Week 7 Regression Runner.

Author: System Integration, Testing & Deployment (Ayşe Özmen)
Milestone: Week 7 - Testing, Quality, Regression & Reliability Evidence
Description:
    1. Verifies upstream pipeline data contracts, Team 1 quality reports (format_check.csv),
       and Team 2 generic matching outputs (canonical_groups.csv / matching_run.json).
    2. Checks Python virtual environment setup parity (Backend + Matching dependencies).
    3. Verifies Backend API end-to-end routes: search, 3-level recursive categories, multi-offer sorting,
       three-valued stock_status filtering, price history, nullable URLs, favorites, price alerts, and errors.
    4. Supports live server testing (--url) and v0.5.0 shared-schema checks (--v05).

Usage:
    # Run full in-process + upstream boundary check:
    python smoke_test.py

    # Run against live deployment:
    python smoke_test.py --url http://185.254.28.195:8000 --v05
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

# Add backend directory to path for in-process execution
repo_root = Path(__file__).resolve().parents[2]
backend_dir = repo_root / "Database & Backend Development Team" / "backend"
sys.path.insert(0, str(backend_dir))


def run_upstream_pipeline_checks():
    """Audit Stage 1 (Collection/Cleaning), Stage 2 (Matching), and setup parity."""
    data_root = repo_root / "Data Collection & Processing Team" / "data"
    tech_clean = data_root / "tech" / "clean"
    tech_prices = data_root / "tech" / "prices"
    format_check_csv = data_root / "reports" / "format_check.csv"
    matches_csv = repo_root / "Product Matching & Hierarchy Problem Team" / "data" / "results" / "product_matches.csv"
    generic_run_json = repo_root / "Product Matching & Hierarchy Problem Team" / "data" / "results" / "generic" / "matching_run.json"
    generic_groups_csv = repo_root / "Product Matching & Hierarchy Problem Team" / "data" / "results" / "generic" / "canonical_groups.csv"

    results = []  # tuples of (status, name, detail) where status in {"PASS", "WARN", "FAIL"}

    # 1. Domain directory coverage (Team 1 Dec 5-14 layout)
    expected_domains = ["tech", "grocery", "cosmetics", "construction", "homegoods", "hobby", "health", "pet"]
    present_domains = [d for d in expected_domains if (data_root / d).is_dir()]
    results.append((
        "PASS" if len(present_domains) == len(expected_domains) else "WARN",
        "Stage 1: Multi-Domain Data Layout",
        f"{len(present_domains)}/{len(expected_domains)} domain folders present",
    ))

    # 2. Fresh tech specs & unique listing_id contract
    beymen_spec = tech_clean / "beymen_specs.csv"
    pozitif_spec = tech_clean / "pozitif_specs.csv"
    if beymen_spec.is_file() and pozitif_spec.is_file():
        with beymen_spec.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            listing_ids = [r.get("listing_id", "").strip() for r in reader]
        unique_ok = bool(listing_ids) and all(listing_ids) and len(listing_ids) == len(set(listing_ids))
        results.append((
            "PASS" if unique_ok else "FAIL",
            "Stage 1: Tech Clean Specs & listing_id",
            f"Beymen={len(listing_ids)} unique IDs, Pozitif present",
        ))
    else:
        results.append(("FAIL", "Stage 1: Tech Clean Specs", "Missing data/tech/clean specs"))

    # 3. Team 1 quality report check (format_check.csv)
    if format_check_csv.is_file():
        with format_check_csv.open(encoding="utf-8-sig", newline="") as f:
            qc_rows = list(csv.DictReader(f))
        dates = sorted({r.get("price_date", "") for r in qc_rows if r.get("price_date")})
        results.append((
            "PASS" if qc_rows else "WARN",
            "Stage 1: Quality Audit (format_check)",
            f"{len(qc_rows)} shop datasets audited; price_date={dates}",
        ))
    else:
        results.append(("WARN", "Stage 1: Quality Audit (format_check)", "format_check.csv missing"))

    # 4. Latest price date & legacy path boundary check (DEF-16 / DEF-17)
    price_files = sorted(tech_prices.glob("beymen_prices_*.csv")) if tech_prices.is_dir() else []
    latest_price_name = price_files[-1].name if price_files else "none"
    legacy_clean_exists = (data_root / "clean").is_dir()
    if price_files:
        with price_files[-1].open(encoding="utf-8-sig", newline="") as f:
            hdr = next(csv.reader(f), [])
        has_date_col = "date" in hdr
        has_obs_col = "observed_at" in hdr
        if not legacy_clean_exists:
            results.append((
                "WARN",
                "Stage 1->2/3 Legacy Paths (DEF-16)",
                f"Latest={latest_price_name}; legacy scripts still read data/clean",
            ))
        if has_date_col and not has_obs_col:
            results.append((
                "WARN",
                "Stage 1->2 Date Column (DEF-17)",
                "Price CSV uses 'date', match_products.py reads 'observed_at'",
            ))
    else:
        results.append(("FAIL", "Stage 1: Fresh Price Files", "No beymen_prices_*.csv found in data/tech/prices"))

    # 5. Generic matcher evaluation output check (generic_matcher.py)
    if generic_run_json.is_file() and generic_groups_csv.is_file():
        meta = json.loads(generic_run_json.read_text(encoding="utf-8"))
        total_listings = meta.get("listings", 0)
        groups = meta.get("product_groups", 0)
        grouped = meta.get("listings_in_groups", 0)
        results.append((
            "PASS" if groups > 0 else "WARN",
            "Stage 2: Generic Matcher (generic-v2)",
            f"{groups} groups ({grouped}/{total_listings} listings) across {len(meta.get('groups_matched', []))} domains",
        ))
    else:
        results.append(("WARN", "Stage 2: Generic Matcher", "generic/matching_run.json or canonical_groups.csv missing"))

    # 6. Legacy phone matching freshness check (DEF-18)
    if matches_csv.is_file():
        with matches_csv.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        sources = sorted({r.get("beymen_price_source", "") for r in rows if r.get("beymen_price_source")})
        fresh_match = any("2026-12-" in s for s in sources)
        results.append((
            "PASS" if fresh_match else "WARN",
            "Stage 2: Legacy Phone Matches (DEF-18)",
            f"{len(rows)} pairs; price_source={sources}",
        ))
    else:
        results.append(("FAIL", "Stage 2: product_matches.csv", "Matching output CSV missing"))

    # 7. Setup parity check (DEF-20)
    missing_matching_deps = [pkg for pkg in ("pandas", "rapidfuzz", "sklearn") if importlib.util.find_spec(pkg) is None]
    if missing_matching_deps:
        results.append((
            "WARN",
            "Setup Parity: Matching Deps (DEF-20)",
            f"Missing in active Python env: {missing_matching_deps} (install root requirements.txt)",
        ))
    else:
        results.append(("PASS", "Setup Parity: Full Env Deps", "Backend + Matching packages available"))

    return results


def setup_in_memory_db():
    from app.database import Base, get_db, make_engine
    from app.main import app
    from app.models import Brand, Category, Offer, PriceHistory, Product, Retailer
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session, sessionmaker

    eng = make_engine("sqlite://", echo=False)
    Base.metadata.create_all(eng)
    SessionLocal = sessionmaker(bind=eng)

    now = datetime.now(timezone.utc)
    with Session(eng) as db:
        pozitif = Retailer(name="Pozitif Teknoloji", website_url="https://www.pt.com.tr")
        samsung = Retailer(name="Samsung", website_url="https://www.samsung.com/tr")
        beymen = Retailer(name="Beymen", website_url="https://www.beymen.com")
        apple = Brand(name="Apple")

        # 3-level category hierarchy
        electronics = Category(name="Elektronik")
        phones = Category(name="Telefon", parent=electronics)
        iphone = Category(name="iPhone", parent=phones)
        db.add_all([pozitif, samsung, beymen, apple, electronics, phones, iphone])
        db.flush()

        p1 = Product(
            name="iPhone 17 Pro 256GB Kozmik Turuncu",
            brand=apple,
            category=iphone,
            model="MG8Q4TU/A",
            variant="256 GB · Kozmik Turuncu",
            image_url="https://img/1.webp",
        )
        p2 = Product(
            name="iPhone 16 128GB Pembe",
            brand=apple,
            category=iphone,
            model="MYEA3TU/A",
            variant="128 GB · Pembe",
            image_url="https://img/2.webp",
        )
        db.add_all([p1, p2])
        db.flush()

        o1 = Offer(
            product=p1,
            retailer=pozitif,
            retailer_product_id="367283",
            listing_id="POZITIF-367283",
            product_url="https://www.pt.com.tr/iphone-17-pro",
            current_price=Decimal("125999.00"),
            condition="new",
            in_stock=True,
            last_updated=now,
        )
        o2 = Offer(
            product=p1,
            retailer=beymen,
            retailer_product_id="1865304",
            listing_id="BEYMEN-1865304",
            product_url="https://www.beymen.com/tr/p_x_1865304",
            current_price=Decimal("119999.00"),
            condition="new",
            in_stock=False,
            last_updated=now,
        )
        o3 = Offer(
            product=p1,
            retailer=samsung,
            retailer_product_id="X1",
            listing_id="SAMSUNG-X1",
            product_url="https://www.samsung.com/tr/x1",
            current_price=Decimal("122679.38"),
            condition="display",
            in_stock=None,
            last_updated=now,
        )
        o4 = Offer(
            product=p2,
            retailer=beymen,
            retailer_product_id="1865305",
            listing_id="BEYMEN-1865305",
            product_url=None,
            current_price=Decimal("64999.00"),
            condition="new",
            in_stock=True,
            last_updated=now,
        )
        db.add_all([o1, o2, o3, o4])
        db.flush()

        db.add_all([
            PriceHistory(offer=o1, price=Decimal("127999.00"), recorded_at=now - timedelta(days=5)),
            PriceHistory(offer=o1, price=Decimal("125999.00"), recorded_at=now - timedelta(days=1)),
            PriceHistory(offer=o3, price=Decimal("123999.00"), recorded_at=now - timedelta(days=3)),
            PriceHistory(offer=o3, price=Decimal("122679.38"), recorded_at=now),
        ])
        db.commit()

    def _override_get_db():
        with SessionLocal() as s:
            yield s

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def make_live_client(base_url: str):
    import urllib.error
    import urllib.request

    class LiveClient:
        def request(self, method: str, path: str, json_body=None):
            url = base_url.rstrip("/") + path
            data_bytes = json.dumps(json_body).encode("utf-8") if json_body is not None else None
            headers = {"Accept": "application/json"}
            if data_bytes is not None:
                headers["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw = resp.read().decode("utf-8")
                    data = json.loads(raw) if raw else None
                    return type("Resp", (), {"status_code": resp.status, "json": lambda: data, "text": raw})()
            except urllib.error.HTTPError as e:
                raw = e.read().decode("utf-8")
                try:
                    data = json.loads(raw) if raw else {}
                except Exception:
                    data = {"detail": str(e)}
                return type("Resp", (), {"status_code": e.code, "json": lambda: data, "text": raw})()

        def get(self, path: str):
            return self.request("GET", path)

        def post(self, path: str, json=None):
            return self.request("POST", path, json_body=json)

        def patch(self, path: str, json=None):
            return self.request("PATCH", path, json_body=json)

        def delete(self, path: str):
            return self.request("DELETE", path)

    return LiveClient()


def run_standalone_smoke(
    base_url: str | None = None,
    in_memory: bool = False,
    check_v05: bool = False,
    skip_pipeline: bool = False,
    strict_pipeline: bool = False,
):
    print("=" * 78)
    print("        PRICEMATCH SYSTEM INTEGRATION & REGRESSION SUITE (WEEK 7)")
    print("        Author: Ayşe Özmen (System Integration & Testing)")
    print("=" * 78)

    pipeline_warnings = 0
    pipeline_failures = 0

    if not skip_pipeline:
        print("[SECTION 1] Upstream Data, Matching & Setup Boundary Verification")
        for status, name, detail in run_upstream_pipeline_checks():
            print(f"[{status}] {name:<44} ({detail})")
            if status == "WARN":
                pipeline_warnings += 1
            elif status == "FAIL":
                pipeline_failures += 1
        print("-" * 78)

    is_live = bool(base_url and not in_memory)
    print("[SECTION 2] Backend & API End-to-End Regression")
    if not is_live:
        print("[INFO] Initializing in-process TestClient with SQLite test fixture...")
        try:
            client = setup_in_memory_db()
        except Exception as e:
            print(f"[FAIL] Failed to initialize in-process test client: {e}")
            sys.exit(1)
    else:
        print(f"[INFO] Running live regression checks against: {base_url}")
        client = make_live_client(base_url)

    checks_passed = 0
    checks_total = 0

    def check(name: str, passed: bool, detail: str = ""):
        nonlocal checks_passed, checks_total
        checks_total += 1
        status = "[PASS]" if passed else "[FAIL]"
        if passed:
            checks_passed += 1
            print(f"{status} {name:<44} ({detail})")
        else:
            print(f"{status} {name:<44} ({detail})")
            print("       -> ERROR: Assertion failed!")

    # 1. Health & Docs
    r = client.get("/health")
    health_ok = r.status_code == 200 and r.json().get("status") == "ok"
    check("GET /health", health_ok, f"status={r.json().get('status')}, db={r.json().get('database')}")

    r = client.get("/docs")
    check("GET /docs", r.status_code == 200, "Swagger UI accessible")

    # 2. Catalog Menus
    r = client.get("/api/v1/categories")
    cats = r.json() if r.status_code == 200 else []
    check("GET /api/v1/categories", r.status_code == 200 and len(cats) >= 1, f"{len(cats)} categories returned")

    r = client.get("/api/v1/brands")
    brands = r.json() if r.status_code == 200 else []
    check("GET /api/v1/brands", r.status_code == 200 and len(brands) >= 1, f"{len(brands)} brands returned")

    r = client.get("/api/v1/retailers")
    ret = r.json() if r.status_code == 200 else []
    stores = ", ".join(x.get("name", "?") for x in ret[:3])
    check("GET /api/v1/retailers", r.status_code == 200 and len(ret) >= 3, f"{len(ret)} stores ({stores})")

    # 3. Search Journey, Empty Search & Validation Edge Cases
    r = client.get("/api/v1/products?q=iPhone&sort=price_asc")
    search_data = r.json() if r.status_code == 200 else {}
    items = search_data.get("items", [])
    check("Search Journey: ?q=iPhone&sort=price_asc", r.status_code == 200 and len(items) >= 1,
          f"{len(items)} item(s) returned, total={search_data.get('meta', {}).get('total_items')}")

    r_empty = client.get("/api/v1/products?q=nonexistent_xyz_product_999")
    empty_items = r_empty.json().get("items", []) if r_empty.status_code == 200 else None
    check("Edge Case: Empty Search Result", r_empty.status_code == 200 and empty_items == [],
          "Returns 200 with items=[] cleanly")

    r_bad_price = client.get("/api/v1/products?min_price=5000&max_price=1000")
    bad_code = r_bad_price.json().get("error", {}).get("code") if r_bad_price.status_code == 422 else None
    check("Edge Case: min_price > max_price (422)", r_bad_price.status_code == 422 and bad_code == "validation_error",
          f"code='{bad_code}'")

    multi_item = max(
        items,
        key=lambda x: (1 if x.get("lowest_price") is not None else 0, x.get("offer_count", 0)),
    ) if items else {}
    target_id = multi_item.get("product_id", 1)

    # 4. Recursive 3-level Category Filter
    if cats:
        populated_cat = next((c for c in cats if c.get("product_count", 0) > 0), cats[0])
        root_cat_id = populated_cat["category_id"]
        rc = client.get(f"/api/v1/products?category_id={root_cat_id}")
        rc_items = rc.json().get("items", []) if rc.status_code == 200 else []
        check("Recursive Category Filter", rc.status_code == 200 and len(rc_items) >= 1,
              f"category_id={root_cat_id} -> {len(rc_items)} products")

    # 5. Multi-Offer Comparison & Three-Valued Stock Semantics
    r = client.get(f"/api/v1/products/{target_id}")
    prod = r.json() if r.status_code == 200 else {}
    offers = prod.get("offers", [])
    has_lowest = any(o.get("is_lowest") for o in offers)
    stock_statuses = [o.get("stock_status") for o in offers]
    check(f"GET /api/v1/products/{target_id} (Multi-Offer)", r.status_code == 200 and len(offers) >= 1 and has_lowest,
          f"{len(offers)} offers, stock_status={stock_statuses}")

    # 6. Stock Filter (in_stock_only=true)
    if not is_live:
        ro = client.get(f"/api/v1/products/{target_id}/offers?in_stock_only=true")
        instock_offers = ro.json() if ro.status_code == 200 else []
        check("Stock Filter: in_stock_only=true",
              ro.status_code == 200 and len(instock_offers) == 1 and instock_offers[0].get("stock_status") == "in_stock",
              f"Only confirmed in_stock returned ({len(instock_offers)})")

    # 7. Price History Endpoint
    r = client.get(f"/api/v1/products/{target_id}/history?days=30")
    hist = r.json() if r.status_code == 200 else {}
    series = hist.get("series", [])
    check("GET /api/v1/products/{id}/history", r.status_code == 200 and len(series) >= 1,
          f"{len(series)} offer price series returned")

    # 8. Nullable URL, Favorites & Alerts Lifecycle
    if not is_live:
        r2 = client.get("/api/v1/products/2")
        p2_offers = r2.json().get("offers", []) if r2.status_code == 200 else []
        has_null_url = any(o.get("product_url") is None for o in p2_offers)
        check("Nullable product_url (DEF-02/05)", r2.status_code == 200 and has_null_url,
              "Null product_url serialized cleanly without 500 error")

        test_user = "ayse-integration-smoke-user"
        rf_post = client.post("/api/v1/favorites", json={"user_key": test_user, "product_id": target_id})
        rf_get = client.get(f"/api/v1/favorites?user_key={test_user}")
        rf_del = client.delete(f"/api/v1/favorites/{target_id}?user_key={test_user}")
        fav_ok = rf_post.status_code in (200, 201) and rf_get.status_code == 200 and len(rf_get.json()) == 1 and rf_del.status_code == 204
        check("Favorites Lifecycle (POST/GET/DELETE)", fav_ok, "Favorite created, listed, and removed")

        ra_post = client.post("/api/v1/alerts", json={"user_key": test_user, "product_id": target_id, "target_price": "125000.00"})
        alert_body = ra_post.json() if ra_post.status_code == 201 else {}
        alert_id = alert_body.get("alert_id")
        triggered = alert_body.get("triggered") is True
        ra_patch = client.patch(f"/api/v1/alerts/{alert_id}?user_key={test_user}", json={"is_active": False}) if alert_id else None
        ra_del = client.delete(f"/api/v1/alerts/{alert_id}?user_key={test_user}") if alert_id else None
        alert_ok = ra_post.status_code == 201 and triggered and ra_patch and ra_patch.status_code == 200 and ra_del and ra_del.status_code == 204
        check("Price Alerts Lifecycle & Trigger", alert_ok, f"triggered={triggered}, paused & cleaned up")

    # 9. Optional v0.5.0 Shared-DB Schema Checks
    if check_v05:
        rfin = client.get("/api/v1/financial/services?page=1&page_size=5")
        fin_total = rfin.json().get("meta", {}).get("total_items") if rfin.status_code == 200 else None
        check("v0.5.0 GET /api/v1/financial/services", rfin.status_code == 200, f"total_items={fin_total}")

        rinf = client.get("/api/v1/inflation/catalog?page=1&page_size=5")
        inf_total = rinf.json().get("meta", {}).get("total_items") if rinf.status_code == 200 else None
        check("v0.5.0 GET /api/v1/inflation/catalog", rinf.status_code == 200, f"total_items={inf_total}")

    # 10. Standard 404 Error Envelope
    r = client.get("/api/v1/products/999999")
    err = r.json() if r.status_code == 404 else {}
    code = err.get("error", {}).get("code")
    check("Error Envelope: 404 Not Found", r.status_code == 404 and code == "not_found", f"code='{code}'")

    print("-" * 78)
    print(f"API REGRESSION RESULT: {checks_passed}/{checks_total} CHECKS PASSED!")
    if not skip_pipeline:
        print(f"UPSTREAM & ENV CHECKS: {pipeline_warnings} warning(s), {pipeline_failures} failure(s)")
    if checks_passed == checks_total and pipeline_failures == 0 and (not strict_pipeline or pipeline_warnings == 0):
        print(">> INTEGRATION REGRESSION HEALTHY (See WARN items above for open defects) <<")
    else:
        print(">> ATTENTION: INTEGRATION CHECKS FAILED <<")
    print("=" * 78)

    if checks_passed != checks_total or pipeline_failures > 0 or (strict_pipeline and pipeline_warnings > 0):
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PriceMatch Week 7 Regression & E2E Smoke Runner")
    parser.add_argument("--url", type=str, default=None, help="Base URL of live backend (e.g. http://185.254.28.195:8000)")
    parser.add_argument("--in-memory", action="store_true", help="Force in-process SQLite execution")
    parser.add_argument("--v05", action="store_true", help="Also run v0.5.0 shared-schema checks (/financial, /inflation)")
    parser.add_argument("--skip-pipeline", action="store_true", help="Skip Team 1/Team 2 local file boundary checks")
    parser.add_argument("--strict-pipeline", action="store_true", help="Exit non-zero if any upstream pipeline warning exists")
    args = parser.parse_args()
    run_standalone_smoke(
        base_url=args.url,
        in_memory=args.in_memory,
        check_v05=args.v05,
        skip_pipeline=args.skip_pipeline,
        strict_pipeline=args.strict_pipeline,
    )
