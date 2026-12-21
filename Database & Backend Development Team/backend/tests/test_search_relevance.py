from sqlalchemy import (
    Column, Integer, String, MetaData,
    Table, create_engine, select
)

from app.schemas import SortOption
from app.services.products import (
    _catalog_prefix_filters,
    _catalog_order,
    _catalog_filters,
)


def test_product_search_relevance():
    engine = create_engine("sqlite://")
    metadata = MetaData()

    cat = Table(
        "search_catalog",
        metadata,
        Column("product_id", Integer, primary_key=True),
        Column("name", String),
        Column("brand", String),
        Column("model", String),
        Column("retailer_count", Integer),
        Column("latest_price", Integer),
    )

    metadata.create_all(engine)

    with engine.begin() as conn:
        conn.execute(cat.insert(), [
            dict(product_id=1, name="Ozmo Hoppo Chocolate",
                 brand="Ozmo", retailer_count=10,
                 latest_price=25),
            dict(product_id=2, name="OPPO A6 Smartphone",
                 brand="OPPO", retailer_count=2,
                 latest_price=15000),
            dict(product_id=3, name="Case for OPPO A6",
                 brand="Generic", retailer_count=5,
                 latest_price=200),
            dict(product_id=4, name="Samsung Galaxy S25",
                 brand="Samsung", retailer_count=3,
                 latest_price=25000),
            dict(product_id=5, name="Apple iPhone 16",
                 brand="Apple", retailer_count=3,
                 latest_price=40000),
        ])

        def search(q, sort=SortOption.relevance):
            where = _catalog_filters(
                cat, q=q, category_id=None,
                brand=None, min_price=None,
                max_price=None, in_stock=None,
            )

            preferred = where + _catalog_prefix_filters(cat, q)

            if conn.execute(
                select(1).select_from(cat)
                .where(*preferred).limit(1)
            ).scalar():
                where = preferred

            return conn.execute(
                select(cat.c.product_id)
                .where(*where)
                .order_by(*_catalog_order(cat, sort, q))
            ).scalars().all()

        assert search("oppo") == [2, 3]
        assert search("OPPO") == [2, 3]
        assert search("hoppo") == [1]
        assert search("sams") == [4]
        assert search("iphone 16") == [5]
        assert search("ppo") == [1, 3, 2]
        assert search("nonexistentproduct") == []
        assert search("oppo", SortOption.price_asc) == [3, 2]

    engine.dispose()
