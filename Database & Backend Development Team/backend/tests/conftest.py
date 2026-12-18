"""Test fixtures: a small, known dataset in the shape of the ``pricematch`` schema.

Tables are created from the ORM models. The database views the API reads are
stand-ins with the same column names: ``v_combined_price_history``,
``product_canonical_map``, the ``v_financial_*`` and ``v_inflation_*`` views are plain tables the
fixture fills, ``v_listings``, ``mv_combined_latest_prices``, ``v_canonical_products`` and ``mv_catalog_browse`` are created
with portable SQL on top of them.

Set ``TEST_DATABASE_URL`` to run on PostgreSQL, e.g.
``TEST_DATABASE_URL=postgresql+psycopg://postgres:pw@localhost:5432/pricematch_test``.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Column, MetaData, Table, Text, text
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db, make_engine
from app.main import app
from app.models import AlertEvent, Category, Favorite, Listing, ListingSpec, PriceAlert, Product
from app.views import (
    financial_comparisons,
    financial_fee_history,
    financial_latest_fees,
    inflation_catalog,
    inflation_price_history,
    price_history,
    product_canonical_map,
    retailer_branding,
)

FINANCIAL = [financial_latest_fees, financial_fee_history, financial_comparisons, inflation_catalog, inflation_price_history]

TEST_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")

shared = MetaData()
retailers = Table("retailers", shared, Column("id", Text, primary_key=True), Column("name", Text), Column("website", Text))

LISTINGS_VIEW = """
CREATE VIEW v_listings AS
SELECT l.id AS listing_id, l.product_id, l.listing_key, l.retailer_product_id, l.raw_product_id, l.source_id,
       r.id AS retailer_id, COALESCE(r.name, l.source_id) AS retailer_name, r.website AS retailer_website,
       CAST(NULL AS TEXT) AS raw_category, CAST(NULL AS TEXT) AS coicop_code,
       l.title, l.product_url, l.image_url, l.item_condition, l.currency, l.in_stock,
       l.availability_checked_at, l.last_seen_at,
       ls.brand, ls.model_code, ls.family, ls.retailer_category, ls.color, ls.color_group, ls.storage_gb, ls.ram_gb,
       ls.screen_size_in, ls.capacity, ls.processor, ls.connectivity, ls.description, ls.is_bundle,
       ls.quality_status, ls.quality_reason, ls.attributes
FROM listings l
LEFT JOIN retailers r ON r.id = l.source_id
LEFT JOIN listing_specs ls ON ls.listing_id = l.id
"""

LATEST_PRICES_VIEW = """
CREATE VIEW mv_combined_latest_prices AS
SELECT l.*, p.price AS latest_price, p.price_date, p.price_source
FROM v_listings l
LEFT JOIN v_combined_price_history p ON p.listing_id = l.listing_id
   AND p.price_date = (SELECT MAX(h.price_date) FROM v_combined_price_history h WHERE h.listing_id = l.listing_id)
"""

CANONICAL_PRODUCTS_VIEW = """
CREATE VIEW v_canonical_products AS
SELECT p.* FROM products p
WHERE NOT EXISTS (SELECT 1 FROM product_canonical_map m WHERE m.original_product_id = p.id)
"""

CATALOG_BROWSE_VIEW = """
CREATE VIEW mv_catalog_browse AS
SELECT p.id AS product_id, p.name, p.brand, p.model, p.category_id, p.category_code,
       COALESCE(NULLIF(p.image_url, ''),
                NULLIF((SELECT MIN(l.image_url) FROM mv_combined_latest_prices l WHERE l.product_id = p.id), '')) AS image_url,
       (SELECT COUNT(*) FROM mv_combined_latest_prices l WHERE l.product_id = p.id) AS offer_count,
       (SELECT COUNT(DISTINCT COALESCE(l.retailer_id, l.source_id)) FROM mv_combined_latest_prices l WHERE l.product_id = p.id) AS retailer_count,
       (SELECT COUNT(*) FROM mv_combined_latest_prices l WHERE l.product_id = p.id AND l.in_stock IS TRUE) AS in_stock_count,
       w.listing_id AS lowest_listing_id, w.latest_price, w.price_date, w.in_stock, w.currency
FROM v_canonical_products p
LEFT JOIN mv_combined_latest_prices w ON w.listing_id = (
    SELECT l.listing_id FROM mv_combined_latest_prices l
    WHERE l.product_id = p.id AND l.latest_price IS NOT NULL AND l.in_stock IS NOT FALSE
    ORDER BY l.latest_price, l.listing_id LIMIT 1)
"""

TODAY = date.today()


@pytest.fixture(scope="session")
def engine():
    eng = make_engine(TEST_URL, echo=False)
    with eng.begin() as conn:
        conn.execute(text("DROP VIEW IF EXISTS mv_catalog_browse"))
        conn.execute(text("DROP VIEW IF EXISTS mv_combined_latest_prices"))
        conn.execute(text("DROP VIEW IF EXISTS v_listings"))
        conn.execute(text("DROP VIEW IF EXISTS v_canonical_products"))
    Base.metadata.create_all(eng)
    shared.create_all(eng)
    price_history.create(eng, checkfirst=True)
    retailer_branding.create(eng, checkfirst=True)
    product_canonical_map.create(eng, checkfirst=True)
    for table in FINANCIAL:
        table.create(eng, checkfirst=True)
    with eng.begin() as conn:
        conn.execute(text(LISTINGS_VIEW))
        conn.execute(text(LATEST_PRICES_VIEW))
        conn.execute(text(CANONICAL_PRODUCTS_VIEW))
        conn.execute(text(CATALOG_BROWSE_VIEW))
    yield eng
    with eng.begin() as conn:
        conn.execute(text("DROP VIEW IF EXISTS mv_catalog_browse"))
        conn.execute(text("DROP VIEW IF EXISTS mv_combined_latest_prices"))
        conn.execute(text("DROP VIEW IF EXISTS v_listings"))
        conn.execute(text("DROP VIEW IF EXISTS v_canonical_products"))
    for table in FINANCIAL:
        table.drop(eng)
    product_canonical_map.drop(eng)
    retailer_branding.drop(eng)
    price_history.drop(eng)
    shared.drop_all(eng)
    Base.metadata.drop_all(eng)
    eng.dispose()


def _price(listing: Listing, days_ago: int, price: str, source: str = "shared_inflation") -> dict:
    return {
        "listing_id": listing.id,
        "product_id": listing.product_id,
        "price_date": TODAY - timedelta(days=days_ago),
        "price": Decimal(price),
        "currency": "TRY",
        "price_source": source,
    }


@pytest.fixture(scope="session")
def seeded(engine) -> dict:
    """Insert the dataset once per test session and return the ids the tests need."""
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        db.execute(
            retailers.insert(),
            [
                {"id": "pozitifteknoloji", "name": "Pozitif Teknoloji", "website": "https://www.pt.com.tr"},
                {"id": "samsung", "name": "Samsung", "website": "https://www.samsung.com/tr"},
                {"id": "beymen", "name": "Beymen", "website": "https://www.beymen.com"},
            ],
        )
        phones = Category(name="Telefon", slug="telefon")
        iphone = Category(name="iPhone", slug="iphone", parent=phones)
        iphone_pro = Category(name="iPhone 17 Pro", slug="iphone-17-pro", parent=iphone)
        accessories = Category(name="Aksesuar", slug="aksesuar")
        groceries = Category(name="Groceries", slug="groceries")
        food = Category(name="Food", slug="food", parent=groceries)
        db.add_all([phones, iphone, iphone_pro, accessories, groceries, food])
        db.flush()

        # Sold by 3 stores; Beymen is cheapest but out of stock, Samsung's stock is unknown.
        p1 = Product(name="iPhone 17 Pro 256GB Kozmik Turuncu", brand="Apple", category=iphone_pro,
                     model="MG8Q4TU/A", variant="256 GB · Kozmik Turuncu", image_url="https://img/1.webp")
        # Sold by one store.
        p2 = Product(name="Galaxy A18 128GB Açık Mavi", brand="Samsung", category=phones, model="SM-A185FLBDTUR")
        # No listings at all.
        p3 = Product(name="iPhone 17 Pro Kılıfı", category=accessories)
        # Cheap accessory for price filters / sorting; its listing is a display unit.
        p4 = Product(name="USB-C Kablo", brand="Apple", category=accessories, model="MW2Q3ZM/A")
        # No category, no brand, one listing without any recorded price.
        p5 = Product(name="Kategorisiz Ürün")
        # Superseded by p1 after matching: hidden from the catalog, its id resolves to p1.
        p6 = Product(name="Apple iPhone 17 Pro 256GB (Beymen)", brand="Apple", category=iphone_pro)
        db.add_all([p1, p2, p3, p4, p5, p6])
        db.flush()
        db.execute(product_canonical_map.insert(), [{"original_product_id": p6.id, "canonical_product_id": p1.id}])

        l1 = Listing(product=p1, source_id="pozitifteknoloji", listing_key="POZITIF-367283", retailer_product_id="367283",
                     title="iPhone 17 Pro 256GB Kozmik Turuncu", product_url="https://www.pt.com.tr/iphone-17-pro",
                     in_stock=True, last_seen_at=now)
        l1.specs = ListingSpec(brand="Apple", model_code="MG8Q4TU/A", color="Kozmik Turuncu", storage_gb=Decimal("256"))
        l2 = Listing(product=p1, source_id="beymen", listing_key="BEYMEN-1865304", retailer_product_id="1865304",
                     title="Apple iPhone 17 Pro 256GB", product_url="https://www.beymen.com/tr/p_x_1865304",
                     in_stock=False, last_seen_at=now)
        l3 = Listing(product=p1, source_id="samsung", listing_key="SAMSUNG-X1", retailer_product_id="X1",
                     title="iPhone 17 Pro 256GB", product_url=None, in_stock=None, last_seen_at=now)
        l4 = Listing(product=p2, source_id="samsung", listing_key="SAMSUNG-SM-A185FLBDTUR", retailer_product_id="SM-A185FLBDTUR",
                     title="Galaxy A18", product_url="https://www.samsung.com/tr/a18", in_stock=True, last_seen_at=now)
        l5 = Listing(product=p4, source_id="pozitifteknoloji", listing_key="POZITIF-9", retailer_product_id="9",
                     title="USB-C Kablo", product_url="https://www.pt.com.tr/usb-c", item_condition="display",
                     in_stock=True, last_seen_at=now)
        l6 = Listing(product=p5, source_id="pozitifteknoloji", listing_key="POZITIF-NOPRICE", title="Kategorisiz Ürün",
                     image_url="https://img/6.webp", in_stock=None, last_seen_at=now)
        # Second Pozitif listing of the same product (colour variant sharing the store page).
        l7 = Listing(product=p4, source_id="pozitifteknoloji", listing_key="POZITIF-9-BLACK", retailer_product_id="9",
                     title="USB-C Kablo Siyah", product_url="https://www.pt.com.tr/usb-c", in_stock=True, last_seen_at=now)
        db.add_all([l1, l2, l3, l4, l5, l6, l7])
        db.flush()

        db.execute(
            price_history.insert(),
            [
                _price(l1, 2, "129999.00"), _price(l1, 1, "127999.00"), _price(l1, 0, "125999.00"), _price(l1, 100, "139999.00"),
                _price(l2, 0, "119999.00"),
                _price(l3, 5, "122679.38", "recorded_sample"),
                _price(l4, 0, "17999.00"),
                _price(l5, 0, "399.00"),
                _price(l7, 0, "449.00"),
            ],
        )
        _seed_financial(db)
        _seed_inflation(db, l1, p1, food)
        db.commit()

        return {
            "p_multi": p1.id, "p_single": p2.id, "p_no_offers": p3.id, "p_cheap": p4.id, "p_bare": p5.id, "p_old": p6.id,
            "l_pozitif": l1.id, "l_beymen": l2.id, "l_samsung": l3.id, "l_bare": l6.id,
            "c_phones": phones.id, "c_iphone": iphone.id, "c_iphone_pro": iphone_pro.id, "c_acc": accessories.id,
            "c_groceries": groceries.id, "c_food": food.id,
            "user": str(uuid4()), "other_user": str(uuid4()),
        }


def _service(sid, retailer, provider, name, card, role, period, fee, currency, days_ago=0, quality="clean", **extra):
    return {
        "service_id": sid, "retailer_id": retailer, "provider_name": provider, "original_name": name, "service_name": name,
        "card_name": card, "service_type": "Annual card fee", "service_variant": extra.get("variant"),
        "fee_type": "annual_card_fee", "card_role": role, "fee_period": period, "category_id": 148,
        "quality_status": quality, "review_reason": extra.get("review_reason"), "application_status": "unknown",
        "product_url": extra.get("url"),
        "observation_id": sid * 10 if fee is not None else None,
        "observation_date": TODAY - timedelta(days=days_ago) if fee is not None else None,
        "fee_amount": Decimal(fee) if fee is not None else None,
        "currency": currency, "currency_source": "recorded_currency" if currency else "unknown",
        "is_zero_fee": (Decimal(fee) == 0) if fee is not None else None,
    }


def _seed_financial(db: Session) -> None:
    db.execute(
        financial_latest_fees.insert(),
        [
            _service(1, "akbank", "Akbank", "Axess Kart Yıllık Ücret", "Axess", "primary", "first_year", "0", "TRY"),
            _service(2, "garantibbva", "Garanti BBVA", "Bonus Kart Yıllık Üyelik Ücreti", "Bonus", "primary", "first_year", "850.00", "TRY", days_ago=3),
            _service(3, "denizbank", "DenizBank", "Bonus Ek Kart Ücreti", "Bonus", "supplementary", "subsequent_years", "425.00", None, quality="needs_review", review_reason="currency missing"),
            _service(4, "akbank", "Akbank", "Wings Kart Yıllık Ücret", "Wings", "primary", "unspecified", None, None),
        ],
    )
    db.execute(
        financial_fee_history.insert(),
        [
            {"observation_id": 20, "service_id": 2, "observation_date": TODAY - timedelta(days=3), "fee_amount": Decimal("850.00"), "currency": "TRY", "currency_source": "recorded_currency", "is_zero_fee": False},
            {"observation_id": 19, "service_id": 2, "observation_date": TODAY - timedelta(days=40), "fee_amount": Decimal("800.00"), "currency": "TRY", "currency_source": "recorded_currency", "is_zero_fee": False},
            {"observation_id": 18, "service_id": 2, "observation_date": TODAY - timedelta(days=500), "fee_amount": Decimal("700.00"), "currency": "TRY", "currency_source": "recorded_currency", "is_zero_fee": False},
            {"observation_id": 10, "service_id": 1, "observation_date": TODAY, "fee_amount": Decimal("0"), "currency": "TRY", "currency_source": "recorded_currency", "is_zero_fee": True},
        ],
    )
    db.execute(
        financial_comparisons.insert(),
        [
            {"comparison_id": 100, "service_a_id": 1, "service_b_id": 2, "provider_a": "Akbank", "provider_b": "Garanti BBVA",
             "service_a": "Axess Kart Yıllık Ücret", "service_b": "Bonus Kart Yıllık Üyelik Ücreti",
             "latest_fee_a": Decimal("0"), "latest_fee_b": Decimal("850.00"), "currency_a": "TRY", "currency_b": "TRY",
             "observation_date_a": TODAY, "observation_date_b": TODAY - timedelta(days=3),
             "card_role_a": "primary", "card_role_b": "primary", "fee_period_a": "first_year", "fee_period_b": "first_year",
             "quality_a": "clean", "quality_b": "clean", "normalized_similarity_score": Decimal("0.8100"),
             "decision": "comparable_service", "passes_basic_fee_checks": True},
            {"comparison_id": 101, "service_a_id": 3, "service_b_id": 2, "provider_a": "DenizBank", "provider_b": "Garanti BBVA",
             "service_a": "Bonus Ek Kart Ücreti", "service_b": "Bonus Kart Yıllık Üyelik Ücreti",
             "latest_fee_a": Decimal("425.00"), "latest_fee_b": Decimal("850.00"), "currency_a": None, "currency_b": "TRY",
             "observation_date_a": TODAY, "observation_date_b": TODAY - timedelta(days=3),
             "card_role_a": "supplementary", "card_role_b": "primary", "fee_period_a": "subsequent_years", "fee_period_b": "first_year",
             "quality_a": "needs_review", "quality_b": "clean", "normalized_similarity_score": Decimal("0.6200"),
             "decision": "different_service", "passes_basic_fee_checks": False},
        ],
    )


def _raw(rid, cat, retailer, provider, name, brand=None, coicop=None, status="raw_only", listing=None, product=None,
         category=None, **extra):
    classification = "coicop_mapped" if category else ("missing_coicop" if coicop is None else "unmapped_coicop")
    return {
        "raw_product_id": rid, "raw_category": cat, "source_id": f"src_{retailer}", "retailer_id": retailer,
        "retailer_name": provider, "product_name": name, "product_key": extra.get("key", name.lower()),
        "variant_key": extra.get("variant"), "brand": brand, "pack_qty": extra.get("qty"), "pack_unit": extra.get("unit"),
        "coicop_code": coicop, "first_seen": TODAY - timedelta(days=60), "last_seen": TODAY,
        "listing_id": listing, "product_id": product, "integration_status": status,
        "category_id": category.id if category else None, "category_name": category.name if category else None,
        "category_slug": category.slug if category else None, "classification_status": classification,
    }


def _seed_inflation(db: Session, l1, p1, food) -> None:
    db.execute(
        inflation_catalog.insert(),
        [
            _raw(10000000001, "01", "migros", "Migros", "Sütaş Tam Yağlı Süt 1 L", brand="Sütaş", coicop="01141",
                 category=food, qty=Decimal("1"), unit="L"),
            _raw(10000000002, "01", "a101", "A101", "Pınar Süt 1 L", brand="Pınar", coicop="01141", category=food,
                 qty=Decimal("1"), unit="L"),
            _raw(10000000003, "01", "a101", "A101", "Ekmek 250 g", coicop=None),
            _raw(80000000001, "08", "pozitifteknoloji", "Pozitif Teknoloji", "iPhone 17 Pro 256GB Kozmik Turuncu",
                 brand="Apple", coicop="08201", status="core_linked", listing=l1.id, product=p1.id),
        ],
    )
    db.execute(
        inflation_price_history.insert(),
        [
            {"raw_product_id": 10000000001, "raw_category": "01", "price_date": TODAY, "price": Decimal("54.90")},
            {"raw_product_id": 10000000001, "raw_category": "01", "price_date": TODAY - timedelta(days=1), "price": Decimal("52.50")},
            {"raw_product_id": 10000000001, "raw_category": "01", "price_date": TODAY - timedelta(days=45), "price": Decimal("49.90")},
            {"raw_product_id": 10000000002, "raw_category": "01", "price_date": TODAY - timedelta(days=2), "price": Decimal("49.75")},
            {"raw_product_id": 80000000001, "raw_category": "08", "price_date": TODAY, "price": Decimal("125999.00")},
        ],
    )


@pytest.fixture
def client(engine, seeded) -> TestClient:
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _override():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def ids(seeded) -> dict:
    return seeded


@pytest.fixture
def clean_user_tables(engine):
    yield
    with Session(engine) as db:
        db.query(AlertEvent).delete()
        db.query(PriceAlert).delete()
        db.query(Favorite).delete()
        db.commit()


@pytest.fixture
def authenticated_client(engine, ids, monkeypatch):
    from uuid import UUID
    from app.auth_tables import auth_metadata, users, sessions
    from app.security import generate_session_token
    from app.services.auth import (
        session_hash, utcnow, DUMMY_HASH
    )

    monkeypatch.setenv("PRICEMATCH_AUTH_ENABLED", "1")

    bind = engine.execution_options(
        schema_translate_map={"public": None}
    )

    auth_metadata.create_all(bind, checkfirst=False)

    try:
        tokens = {}

        with Session(bind) as db:
            for key in ["user", "other_user"]:
                uid = UUID(ids[key])
                token = "pm_" + generate_session_token()
                now = utcnow()

                db.execute(users.insert().values(
                    id=uid,
                    email=f"{key}@example.com",
                    password_hash=DUMMY_HASH,
                    email_opt_in=False,
                    created_at=now,
                    is_active=True
                ))

                db.execute(sessions.insert().values(
                    id=uuid4(),
                    user_id=uid,
                    token_hash=session_hash(token),
                    created_at=now,
                    expires_at=now + timedelta(hours=24)
                ))

                tokens[key] = token

            db.commit()

        def override_db():
            with Session(bind) as db:
                yield db

        app.dependency_overrides[get_db] = override_db

        with TestClient(
            app,
            base_url="https://testserver",
            headers={
                "Authorization": "Bearer " + tokens["user"]
            }
        ) as c:

            c.other_user_headers = {
                "Authorization":
                    "Bearer " + tokens["other_user"]
            }

            yield c

    finally:
        app.dependency_overrides.clear()
        auth_metadata.drop_all(bind)
