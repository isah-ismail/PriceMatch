"""PriceMatch System Integration Smoke & End-to-End Verification Runner.

Author: System Integration, Testing & Deployment (Ayşe Özmen)
Milestone: Week 5 - Search-to-Results Journey, Stock Semantics, Favorites, Alerts & Shared-DB Checks
Description: Standalone CLI integration runner to verify backend API, 3-level categories,
multi-offer price comparison, three-valued stock filtering, price history, favorites,
price alerts, nullable URL handling, and optional v0.5.0 shared-schema endpoints.

Usage:
    # Run in-process with zero setup (in-memory SQLite test fixture against current main):
    python smoke_test.py

    # Run against a live local or deployed server (e.g. server 119 or 195):
    python smoke_test.py --url http://127.0.0.1:8000
    python smoke_test.py --url http://127.0.0.1:8000 --v05
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

# Add backend directory to path for in-process execution
repo_root = Path(__file__).resolve().parents[2]
backend_dir = repo_root / "Database & Backend Development Team" / "backend"
sys.path.insert(0, str(backend_dir))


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

        # Product 1: Canonical multi-offer smartphone
        p1 = Product(
            name="iPhone 17 Pro 256GB Kozmik Turuncu",
            brand=apple,
            category=iphone,
            model="MG8Q4TU/A",
            variant="256 GB · Kozmik Turuncu",
            image_url="https://img/1.webp",
        )
        # Product 2: Offer with null URL (Testing DEF-02 / DEF-05)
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

        # Offers:
        # o2 is cheapest (119,999) but out_of_stock -> must NOT be lowest_price
        # o3 has unknown stock (122,679.38) -> eligible and lowest_price
        # o1 is confirmed in_stock (125,999)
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

        # Price history points for /history endpoint verification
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
    import json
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


def run_standalone_smoke(base_url: str | None = None, in_memory: bool = False, check_v05: bool = False):
    print("=" * 72)
    print("        PRICEMATCH SYSTEM INTEGRATION TEST SUITE (WEEK 5)")
    print("        Author: Ayşe Özmen (System Integration & Testing)")
    print("=" * 72)

    is_live = bool(base_url and not in_memory)
    if not is_live:
        print("[INFO] Initializing in-process TestClient with Week 5 SQLite test fixture...")
        try:
            client = setup_in_memory_db()
        except Exception as e:
            print(f"[FAIL] Failed to initialize in-process test client: {e}")
            sys.exit(1)
    else:
        print(f"[INFO] Running live integration checks against: {base_url}")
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

    # 2. Catalog Menus (Categories, Brands, Retailers)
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

    # 3. Search-to-Results Journey + Sorting
    r = client.get("/api/v1/products?q=iPhone&sort=price_asc")
    search_data = r.json() if r.status_code == 200 else {}
    items = search_data.get("items", [])
    check("Search Journey: ?q=iPhone&sort=price_asc", r.status_code == 200 and len(items) >= 1,
          f"{len(items)} item(s) returned, total={search_data.get('meta', {}).get('total_items')}")

    # Prefer the multi-offer product for offer comparison, stock filter, and history checks
    multi_item = max(items, key=lambda x: x.get("offer_count", 0)) if items else {}
    target_id = multi_item.get("product_id", 1)

    # 4. Recursive 3-level Category Filter (Root category should match descendant products)
    if cats:
        root_cat_id = cats[0]["category_id"]
        rc = client.get(f"/api/v1/products?category_id={root_cat_id}")
        rc_items = rc.json().get("items", []) if rc.status_code == 200 else []
        check("Recursive Category Filter", rc.status_code == 200 and len(rc_items) >= 1,
              f"category_id={root_cat_id} -> {len(rc_items)} products")

    # 5. Product Detail, Multi-Offer Comparison & Three-Valued Stock Semantics
    r = client.get(f"/api/v1/products/{target_id}")
    prod = r.json() if r.status_code == 200 else {}
    offers = prod.get("offers", [])
    has_lowest = any(o.get("is_lowest") for o in offers)
    stock_statuses = [o.get("stock_status") for o in offers]
    check(f"GET /api/v1/products/{target_id} (Multi-Offer)", r.status_code == 200 and len(offers) >= 1 and has_lowest,
          f"{len(offers)} offers, stock_status={stock_statuses}")

    # 6. Offers filter (in_stock_only=true must drop out_of_stock AND unknown in fixture)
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

    # 8. Nullable URL & Shared Listing Identity Checks (In-process fixture)
    if not is_live:
        r2 = client.get("/api/v1/products/2")
        p2_offers = r2.json().get("offers", []) if r2.status_code == 200 else []
        has_null_url = any(o.get("product_url") is None for o in p2_offers)
        check("Nullable product_url (DEF-02/05)", r2.status_code == 200 and has_null_url,
              "Null product_url serialized cleanly without 500 error")

        # 9. Favorites & Price Alerts Round-Trip (Week 4-5 main contract using user_key)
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

    # 10. Optional v0.5.0 Shared-DB Schema Checks (Financial & Inflation Catalog)
    if check_v05:
        rfin = client.get("/api/v1/financial/services?page=1&page_size=5")
        fin_total = rfin.json().get("meta", {}).get("total_items") if rfin.status_code == 200 else None
        check("v0.5.0 GET /api/v1/financial/services", rfin.status_code == 200, f"total_items={fin_total}")

        rinf = client.get("/api/v1/inflation/catalog?page=1&page_size=5")
        inf_total = rinf.json().get("meta", {}).get("total_items") if rinf.status_code == 200 else None
        check("v0.5.0 GET /api/v1/inflation/catalog", rinf.status_code == 200, f"total_items={inf_total}")

    # 11. Standard 404 Error Envelope
    r = client.get("/api/v1/products/999999")
    err = r.json() if r.status_code == 404 else {}
    code = err.get("error", {}).get("code")
    check("Error Envelope: 404 Not Found", r.status_code == 404 and code == "not_found", f"code='{code}'")

    print("-" * 72)
    print(f"RESULT: {checks_passed}/{checks_total} CHECKS PASSED!")
    if checks_passed == checks_total:
        print(">> ALL WEEK 5 INTEGRATION CHECKS GREEN — SYSTEM HEALTHY <<")
    else:
        print(">> ATTENTION: SOME INTEGRATION CHECKS FAILED <<")
    print("=" * 72)

    if checks_passed != checks_total:
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PriceMatch Week 5 Integration & E2E Smoke Runner")
    parser.add_argument("--url", type=str, default=None, help="Base URL of live backend (e.g. http://127.0.0.1:8000)")
    parser.add_argument("--in-memory", action="store_true", help="Force in-process SQLite execution")
    parser.add_argument("--v05", action="store_true", help="Also run v0.5.0 shared-schema checks (/financial, /inflation)")
    args = parser.parse_args()
    run_standalone_smoke(base_url=args.url, in_memory=args.in_memory, check_v05=args.v05)
