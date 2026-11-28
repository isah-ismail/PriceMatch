"""Test fixtures: a small, known dataset in the shape of the ``pricematch`` schema.

Tables are created from the ORM models. The database views the API reads are
stand-ins with the same column names: ``v_combined_price_history`` and
``product_canonical_map`` are plain tables the fixture fills, ``v_combined_latest_prices``
and ``v_canonical_products`` are created with portable SQL on top of them.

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
from app.views import price_history, product_canonical_map

TEST_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")

shared = MetaData()
retailers = Table("retailers", shared, Column("id", Text, primary_key=True), Column("name", Text), Column("website", Text))

LATEST_PRICES_VIEW = """
CREATE VIEW v_combined_latest_prices AS
SELECT l.id AS listing_id, l.product_id, l.listing_key, l.retailer_product_id, l.raw_product_id, l.source_id,
       r.id AS retailer_id, COALESCE(r.name, l.source_id) AS retailer_name, r.website AS retailer_website,
       CAST(NULL AS TEXT) AS raw_category, CAST(NULL AS TEXT) AS coicop_code,
       l.title, l.product_url, l.image_url, l.item_condition, l.currency, l.in_stock,
       l.availability_checked_at, l.last_seen_at,
       ls.brand, ls.model_code, ls.family, ls.retailer_category, ls.color, ls.color_group, ls.storage_gb, ls.ram_gb,
       ls.screen_size_in, ls.capacity, ls.processor, ls.connectivity, ls.description, ls.is_bundle,
       ls.quality_status, ls.quality_reason, ls.attributes,
       p.price AS latest_price, p.price_date, p.price_source
FROM listings l
LEFT JOIN retailers r ON r.id = l.source_id
LEFT JOIN listing_specs ls ON ls.listing_id = l.id
LEFT JOIN v_combined_price_history p ON p.listing_id = l.id
   AND p.price_date = (SELECT MAX(h.price_date) FROM v_combined_price_history h WHERE h.listing_id = l.id)
"""

CANONICAL_PRODUCTS_VIEW = """
CREATE VIEW v_canonical_products AS
SELECT p.* FROM products p
WHERE NOT EXISTS (SELECT 1 FROM product_canonical_map m WHERE m.product_id = p.id)
"""

TODAY = date.today()


@pytest.fixture(scope="session")
def engine():
    eng = make_engine(TEST_URL, echo=False)
    with eng.begin() as conn:
        conn.execute(text("DROP VIEW IF EXISTS v_combined_latest_prices"))
        conn.execute(text("DROP VIEW IF EXISTS v_canonical_products"))
    Base.metadata.create_all(eng)
    shared.create_all(eng)
    price_history.create(eng, checkfirst=True)
    product_canonical_map.create(eng, checkfirst=True)
    with eng.begin() as conn:
        conn.execute(text(LATEST_PRICES_VIEW))
        conn.execute(text(CANONICAL_PRODUCTS_VIEW))
    yield eng
    with eng.begin() as conn:
        conn.execute(text("DROP VIEW IF EXISTS v_combined_latest_prices"))
        conn.execute(text("DROP VIEW IF EXISTS v_canonical_products"))
    product_canonical_map.drop(eng)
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
        db.add_all([phones, iphone, iphone_pro, accessories])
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
        db.execute(product_canonical_map.insert(), [{"product_id": p6.id, "canonical_product_id": p1.id}])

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
        db.commit()

        return {
            "p_multi": p1.id, "p_single": p2.id, "p_no_offers": p3.id, "p_cheap": p4.id, "p_bare": p5.id, "p_old": p6.id,
            "l_pozitif": l1.id, "l_beymen": l2.id, "l_samsung": l3.id, "l_bare": l6.id,
            "c_phones": phones.id, "c_iphone": iphone.id, "c_iphone_pro": iphone_pro.id, "c_acc": accessories.id,
            "user": str(uuid4()), "other_user": str(uuid4()),
        }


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
