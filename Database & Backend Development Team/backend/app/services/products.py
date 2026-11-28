"""Database queries behind the product endpoints.

Products and categories come from the ``pricematch`` tables; everything about a
listing (retailer, specs, latest recorded price) comes from the
``v_combined_latest_prices`` view and history from ``v_combined_price_history``.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..models import Category, Product
from ..schemas import OfferSortOption, SortOption, StockStatus
from ..views import latest_prices as lp
from ..views import price_history as ph

# An offer counts towards the lowest price unless the store explicitly says it is out of stock.
_NOT_OUT_OF_STOCK = lp.c.in_stock.isnot(False)
_PRICED = lp.c.latest_price.isnot(None)


def _listing_rows(retailer_id: str | None):
    stmt = select(lp)
    if retailer_id is not None:
        stmt = stmt.where(lp.c.retailer_id == retailer_id)
    return stmt


def offer_count_subquery(retailer_id: str | None = None):
    rows = _listing_rows(retailer_id).subquery()
    return (
        select(
            rows.c.product_id.label("product_id"),
            func.count(rows.c.listing_id).label("offer_count"),
            func.count(func.distinct(func.coalesce(rows.c.retailer_id, rows.c.source_id))).label("retailer_count"),
            func.sum(case((rows.c.in_stock.is_(True), 1), else_=0)).label("in_stock_count"),
            func.min(rows.c.image_url).label("image_url"),
        )
        .group_by(rows.c.product_id)
        .subquery("offer_counts")
    )


def lowest_offer_subquery(retailer_id: str | None = None):
    """The cheapest priced listing per product that is not reported out of stock."""
    rows = _listing_rows(retailer_id).where(_PRICED, _NOT_OUT_OF_STOCK).subquery()
    ranked = select(
        rows.c.product_id,
        rows.c.latest_price,
        rows.c.price_date,
        rows.c.in_stock,
        rows.c.currency,
        func.row_number()
        .over(partition_by=rows.c.product_id, order_by=[rows.c.latest_price, rows.c.listing_id])
        .label("rn"),
    ).subquery()
    return select(ranked).where(ranked.c.rn == 1).subquery("lowest")


def category_subtree(category_id: int) -> Select:
    """Ids of a category and every descendant (any depth)."""
    tree = select(Category.id).where(Category.id == category_id).cte(recursive=True)
    tree = tree.union_all(select(Category.id).join(tree, Category.parent_id == tree.c.id))
    return select(tree.c.id)


def _summary_select(counts, lowest):
    return (
        select(Product, Category, counts, lowest)
        .outerjoin(Category, Product.category_id == Category.id)
        .outerjoin(counts, counts.c.product_id == Product.id)
        .outerjoin(lowest, lowest.c.product_id == Product.id)
    )


def _summary_rows(rows) -> list[dict]:
    items = []
    for row in rows:
        product, category = row[0], row[1]
        stock = None
        if row.latest_price is not None:
            stock = StockStatus.in_stock if row.in_stock else StockStatus.unknown
        items.append(
            {
                "product_id": product.id,
                "name": product.name,
                "brand": {"name": product.brand} if product.brand else None,
                "category": _category_ref(category),
                "model": product.model,
                "variant": product.variant,
                "image_url": product.image_url or row.image_url,
                "lowest_price": row.latest_price,
                "price_date": row.price_date,
                "stock_status": stock,
                "currency": row.currency or "TRY",
                "offer_count": row.offer_count or 0,
                "retailer_count": row.retailer_count or 0,
            }
        )
    return items


def _category_ref(category: Category | None) -> dict | None:
    if category is None:
        return None
    return {"category_id": category.id, "name": category.name, "parent_category_id": category.parent_id}


def _apply_filters(
    stmt: Select,
    counts,
    lowest,
    *,
    q: str | None,
    category_id: int | None,
    brand: str | None,
    retailer_id: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    in_stock: bool | None,
) -> Select:
    if q:
        for token in q.strip().split():
            pattern = f"%{token}%"
            stmt = stmt.where(
                or_(
                    Product.name.ilike(pattern),
                    Product.brand.ilike(pattern),
                    Product.model.ilike(pattern),
                    Product.variant.ilike(pattern),
                )
            )
    if category_id is not None:
        stmt = stmt.where(Product.category_id.in_(category_subtree(category_id)))
    if brand is not None:
        stmt = stmt.where(func.lower(Product.brand) == brand.strip().lower())
    if retailer_id is not None:
        stmt = stmt.where(counts.c.product_id.isnot(None))
    if min_price is not None:
        stmt = stmt.where(lowest.c.latest_price >= min_price)
    if max_price is not None:
        stmt = stmt.where(lowest.c.latest_price <= max_price)
    if in_stock is True:
        stmt = stmt.where(counts.c.in_stock_count > 0)
    elif in_stock is False:
        stmt = stmt.where(func.coalesce(counts.c.in_stock_count, 0) == 0)
    return stmt


def search_products(
    db: Session,
    *,
    q: str | None = None,
    category_id: int | None = None,
    brand: str | None = None,
    retailer_id: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    in_stock: bool | None = None,
    sort: SortOption = SortOption.relevance,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """Return (rows, total). Each row is a dict ready for ``ProductSummary``."""
    counts = offer_count_subquery(retailer_id)
    lowest = lowest_offer_subquery(retailer_id)
    base = _apply_filters(
        _summary_select(counts, lowest),
        counts,
        lowest,
        q=q,
        category_id=category_id,
        brand=brand,
        retailer_id=retailer_id,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
    )

    total = db.scalar(select(func.count()).select_from(base.order_by(None).subquery())) or 0

    price = lowest.c.latest_price
    no_price_last = case((price.is_(None), 1), else_=0)
    if sort == SortOption.relevance:
        # Heuristic until pg_trgm ranking: sold by more stores first, then shorter names, then price.
        order = [func.coalesce(counts.c.retailer_count, 0).desc(), func.length(Product.name).asc(), no_price_last, price.asc()]
    elif sort == SortOption.price_asc:
        order = [no_price_last, price.asc(), Product.name.asc()]
    elif sort == SortOption.price_desc:
        order = [no_price_last, price.desc(), Product.name.asc()]
    elif sort == SortOption.name_desc:
        order = [Product.name.desc()]
    else:
        order = [Product.name.asc()]
    order.append(Product.id.asc())

    rows = db.execute(base.order_by(*order).offset((page - 1) * page_size).limit(page_size)).all()
    return _summary_rows(rows), int(total)


def summaries_by_id(db: Session, product_ids: list[int]) -> dict[int, dict]:
    """``ProductSummary`` dicts keyed by product id, for favorites and alerts."""
    if not product_ids:
        return {}
    rows = db.execute(
        _summary_select(offer_count_subquery(), lowest_offer_subquery()).where(Product.id.in_(product_ids))
    ).all()
    return {item["product_id"]: item for item in _summary_rows(rows)}


def get_product(db: Session, product_id: int) -> Product | None:
    return db.scalar(select(Product).where(Product.id == product_id).options(selectinload(Product.category)))


def product_offers(db: Session, product_id: int) -> list:
    return db.execute(select(lp).where(lp.c.product_id == product_id).order_by(lp.c.listing_id)).all()


def _offer_dict(row, lowest_id: int | None) -> dict:
    return {
        "offer_id": row.listing_id,
        "retailer": {"retailer_id": row.retailer_id or row.source_id, "name": row.retailer_name or row.source_id},
        "retailer_product_id": row.retailer_product_id,
        "listing_id": row.listing_key,
        "retailer_product_name": row.title,
        "condition": row.item_condition,
        "product_url": row.product_url,
        "price": row.latest_price,
        "price_date": row.price_date,
        "price_age_days": (date.today() - row.price_date).days if row.price_date else None,
        "price_source": row.price_source,
        "currency": row.currency,
        "in_stock": row.in_stock,
        "stock_status": StockStatus.from_flag(row.in_stock),
        "last_updated": row.last_seen_at or row.availability_checked_at,
        "is_lowest": row.listing_id == lowest_id,
        "specs": {
            "brand": row.brand,
            "model_code": row.model_code,
            "family": row.family,
            "color": row.color,
            "storage_gb": row.storage_gb,
            "ram_gb": row.ram_gb,
            "screen_size_in": row.screen_size_in,
            "capacity": row.capacity,
            "processor": row.processor,
            "connectivity": row.connectivity,
            "is_bundle": row.is_bundle,
        },
    }


def sorted_offers(
    offers: list, *, sort: OfferSortOption = OfferSortOption.price_asc, in_stock_only: bool = False
) -> list[dict]:
    """Serialize listings sorted by price (unpriced last) and flag the cheapest not-out-of-stock one."""
    rows = [o for o in offers if not in_stock_only or o.in_stock is True]
    desc = sort == OfferSortOption.price_desc

    def key(o):
        if o.latest_price is None:
            return (1, Decimal(0), o.retailer_name or "")
        return (0, -o.latest_price if desc else o.latest_price, o.retailer_name or "")

    rows.sort(key=key)

    candidates = [o for o in offers if o.latest_price is not None and o.in_stock is not False]
    lowest_id = min(candidates, key=lambda o: (o.latest_price, o.listing_id)).listing_id if candidates else None
    return [_offer_dict(o, lowest_id) for o in rows]


def product_detail_dict(product: Product, offers: list) -> dict:
    rows = sorted_offers(offers)
    lowest = next((o for o in rows if o["is_lowest"]), None)
    return {
        "product_id": product.id,
        "name": product.name,
        "brand": {"name": product.brand} if product.brand else None,
        "category": _category_ref(product.category),
        "model": product.model,
        "variant": product.variant,
        "barcode": product.barcode,
        "image_url": product.image_url or next((o.image_url for o in offers if o.image_url), None),
        "lowest_price": lowest["price"] if lowest else None,
        "price_date": lowest["price_date"] if lowest else None,
        "stock_status": lowest["stock_status"] if lowest else None,
        "currency": lowest["currency"] if lowest else (rows[0]["currency"] if rows else "TRY"),
        "offer_count": len(offers),
        "retailer_count": len({o.retailer_id or o.source_id for o in offers}),
        "offers": rows,
    }


def price_history(db: Session, offers: list, *, days: int = 30, retailer_id: str | None = None) -> list[dict]:
    since = date.today() - timedelta(days=days)
    offers = [o for o in offers if retailer_id is None or (o.retailer_id or o.source_id) == retailer_id]
    if not offers:
        return []

    ids = [o.listing_id for o in offers]
    rows = db.execute(
        select(ph.c.listing_id, ph.c.price_date, ph.c.price, ph.c.price_source)
        .where(ph.c.listing_id.in_(ids), ph.c.price_date >= since)
        .order_by(ph.c.listing_id, ph.c.price_date)
    ).all()

    by_listing: dict[int, list[dict]] = {i: [] for i in ids}
    for listing_id, price_date, price, source in rows:
        by_listing[listing_id].append({"recorded_at": price_date, "price": price, "price_source": source})

    return [
        {
            "offer_id": o.listing_id,
            "retailer": {"retailer_id": o.retailer_id or o.source_id, "name": o.retailer_name or o.source_id},
            "currency": o.currency,
            "points": by_listing[o.listing_id],
        }
        for o in offers
    ]


# ------------------------------------------------------------------ catalog


def list_categories(db: Session) -> list[dict]:
    count_sq = select(Product.category_id, func.count(Product.id).label("n")).group_by(Product.category_id).subquery()
    rows = db.execute(
        select(Category, func.coalesce(count_sq.c.n, 0))
        .outerjoin(count_sq, count_sq.c.category_id == Category.id)
        .where(Category.is_active.is_(True))
        .order_by(Category.parent_id.nulls_first(), Category.sort_order, Category.name)
    ).all()
    parent_of = {c.id: c.parent_id for c, _ in rows}
    totals = {c.id: 0 for c, _ in rows}
    for c, n in rows:
        node = c.id
        while node is not None and node in totals:
            totals[node] += int(n)
            node = parent_of.get(node)
    return [
        {
            "category_id": c.id,
            "name": c.name,
            "slug": c.slug,
            "parent_category_id": c.parent_id,
            "product_count": totals[c.id],
        }
        for c, _ in rows
    ]


def list_brands(db: Session) -> list[dict]:
    rows = db.execute(
        select(Product.brand, func.count(Product.id))
        .where(Product.brand.isnot(None))
        .group_by(Product.brand)
        .order_by(Product.brand)
    ).all()
    return [{"name": brand, "product_count": int(n)} for brand, n in rows]


def list_retailers(db: Session) -> list[dict]:
    retailer = func.coalesce(lp.c.retailer_id, lp.c.source_id)
    rows = db.execute(
        select(
            retailer,
            func.max(func.coalesce(lp.c.retailer_name, lp.c.source_id)),
            func.max(lp.c.retailer_website),
            func.count(lp.c.listing_id),
        )
        .group_by(retailer)
        .order_by(func.max(func.coalesce(lp.c.retailer_name, lp.c.source_id)))
    ).all()
    return [{"retailer_id": rid, "name": name, "website_url": site, "offer_count": int(n)} for rid, name, site, n in rows]
