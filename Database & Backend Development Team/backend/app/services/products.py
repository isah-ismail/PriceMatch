"""Database queries behind the product endpoints.

The catalog is ``v_canonical_products`` (products not superseded by a match);
a superseded id is resolved through ``product_canonical_map``. The product list
reads ``mv_catalog_browse`` (one indexed row per canonical product with its offer
counts and cheapest listing). Everything about a listing (retailer, specs, latest
recorded price) comes from ``mv_combined_latest_prices`` and history from
``v_combined_price_history``.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Select, and_, case, func, or_, select, true
from sqlalchemy.orm import Session

from ..models import Category
from ..schemas import OfferSortOption, SortOption, StockStatus
from ..views import canonical_products as cp
from ..views import catalog_browse as cb
from ..views import latest_prices as lp
from ..views import retailer_branding as rb
from ..views import price_history as ph
from ..views import product_canonical_map as pcm

def listing_summary(retailer_id: str | None = None, product_ids=None):
    """Per-product offer counts and the cheapest listing, from one pass over the price view.

    The view computes the latest price for every listing, so it is read once (a CTE)
    and both aggregates are derived from it. Pass ``product_ids`` to keep that pass small.
    """
    rows = select(lp)
    if retailer_id is not None:
        rows = rows.where(lp.c.retailer_id == retailer_id)
    if product_ids is not None:
        rows = rows.where(lp.c.product_id.in_(product_ids))
    rows = rows.cte("listing_rows")

    counts = (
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

    # The cheapest priced listing per product that is not reported out of stock.
    ranked = (
        select(
            rows.c.product_id,
            rows.c.latest_price,
            rows.c.price_date,
            rows.c.in_stock,
            rows.c.currency,
            func.row_number()
            .over(partition_by=rows.c.product_id, order_by=[rows.c.latest_price, rows.c.listing_id])
            .label("rn"),
        )
        .where(rows.c.latest_price.isnot(None), rows.c.in_stock.isnot(False))
        .subquery()
    )
    lowest = select(ranked).where(ranked.c.rn == 1).subquery("lowest")
    return counts, lowest


def category_subtree(category_id: int) -> Select:
    """Ids of a category and every descendant (any depth)."""
    tree = select(Category.id).where(Category.id == category_id).cte(recursive=True)
    tree = tree.union_all(select(Category.id).join(tree, Category.parent_id == tree.c.id))
    return select(tree.c.id)


def _summary_select(counts, lowest):
    return (
        select(
            cp.c.id.label("product_id"),
            cp.c.name,
            cp.c.brand,
            cp.c.model,
            cp.c.variant,
            cp.c.barcode,
            cp.c.image_url,
            Category.id.label("category_id"),
            Category.name.label("category_name"),
            Category.parent_id.label("category_parent_id"),
            counts.c.offer_count,
            counts.c.retailer_count,
            counts.c.image_url.label("listing_image_url"),
            lowest.c.latest_price,
            lowest.c.price_date,
            lowest.c.in_stock,
            lowest.c.currency,
        )
        .select_from(cp)
        .outerjoin(Category, cp.c.category_id == Category.id)
        .outerjoin(counts, counts.c.product_id == cp.c.id)
        .outerjoin(lowest, lowest.c.product_id == cp.c.id)
    )


def _summary_dict(row) -> dict:
    stock = None
    if row.latest_price is not None:
        stock = StockStatus.in_stock if row.in_stock else StockStatus.unknown
    category = None
    if row.category_id is not None:
        category = {"category_id": row.category_id, "name": row.category_name, "parent_category_id": row.category_parent_id}
    return {
        "product_id": row.product_id,
        "name": row.name,
        "brand": {"name": row.brand} if row.brand else None,
        "category": category,
        "model": row.model,
        "variant": row._mapping.get("variant"),
        "image_url": row.image_url or row._mapping.get("listing_image_url"),
        "lowest_price": row.latest_price,
        "price_date": row.price_date,
        "stock_status": stock,
        "currency": row.currency or "TRY",
        "offer_count": row.offer_count or 0,
        "retailer_count": row.retailer_count or 0,
    }


def _store_catalog(retailer_id: str):
    """``mv_catalog_browse``-shaped rows that count only one store's listings."""
    counts, lowest = listing_summary(retailer_id)
    return (
        select(
            cp.c.id.label("product_id"),
            cp.c.name,
            cp.c.brand,
            cp.c.model,
            cp.c.category_id,
            func.coalesce(func.nullif(cp.c.image_url, ""), counts.c.image_url).label("image_url"),
            counts.c.offer_count,
            counts.c.retailer_count,
            counts.c.in_stock_count,
            lowest.c.latest_price,
            lowest.c.price_date,
            lowest.c.in_stock,
            lowest.c.currency,
        )
        .join(counts, counts.c.product_id == cp.c.id)
        .outerjoin(lowest, lowest.c.product_id == cp.c.id)
        .subquery("store_catalog")
    )


def _catalog_filters(cat, *, q, category_id, brand, min_price, max_price, in_stock) -> list:
    where = []
    if q:
        for token in q.strip().split():
            escaped = token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            where.append(or_(cat.c.name.ilike(pattern, escape="\\"), cat.c.brand.ilike(pattern, escape="\\"), cat.c.model.ilike(pattern, escape="\\")))
    if category_id is not None:
        where.append(cat.c.category_id.in_(category_subtree(category_id)))
    if brand is not None:
        where.append(func.lower(cat.c.brand) == brand.strip().lower())
    if min_price is not None:
        where.append(cat.c.latest_price >= min_price)
    if max_price is not None:
        where.append(cat.c.latest_price <= max_price)
    if in_stock is True:
        where.append(cat.c.in_stock_count > 0)
    elif in_stock is False:
        where.append(cat.c.in_stock_count == 0)
    return where


def _catalog_prefix_filters(cat, q):
    """Match the beginning of words, not arbitrary interior substrings."""
    filters = []
    for token in (q or "").strip().split():
        pattern = r"(?i)(?<!\w)" + re.escape(token)
        filters.append(or_(
            cat.c.name.regexp_match(pattern),
            cat.c.brand.regexp_match(pattern),
            cat.c.model.regexp_match(pattern),
        ))
    return filters


def _catalog_order(cat, sort: SortOption, q=None) -> list:
    price = cat.c.latest_price
    if sort == SortOption.relevance:
        # Heuristic until pg_trgm ranking: sold by more stores first, then shorter names, then price.
        # Same order as the default index of mv_catalog_browse.
        order = [cat.c.retailer_count.desc(), func.length(cat.c.name), price.asc().nulls_last()]
    elif sort == SortOption.price_asc:
        order = [price.asc().nulls_last(), cat.c.name]
    elif sort == SortOption.price_desc:
        order = [price.desc().nulls_last(), cat.c.name]
    elif sort == SortOption.name_desc:
        order = [cat.c.name.desc()]
    else:
        order = [cat.c.name]
    if sort == SortOption.relevance and q and q.strip():
        relevance = [
            case(
                (func.lower(func.trim(cat.c.brand)) == q.strip().lower(), 0),
                else_=1,
            )
        ]

        for token in q.strip().split():
            pattern = r"(?i)(?<!\w)" + re.escape(token) + r"(?!\w)"
            relevance.append(case(
                (or_(
                    cat.c.name.regexp_match(pattern),
                    cat.c.brand.regexp_match(pattern),
                    cat.c.model.regexp_match(pattern),
                ), 0),
                else_=1,
            ))

        order = relevance + order

    return [*order, cat.c.product_id]


def _text_search_page(db, cat, where, prefix_filters, *, q, sort, page, page_size):
    """Share the catalog match scan between pagination and the exact result count."""
    matches = (
        select(cat, case((and_(*prefix_filters), True), else_=False).label("prefix_match"))
        .where(*where)
        .cte("catalog_matches")
    )
    counts = (
        select(
            func.count().label("all_matches"),
            func.count().filter(matches.c.prefix_match).label("prefix_matches"),
        )
        .select_from(matches)
        .cte("catalog_match_counts")
    )
    page_rows = (
        select(matches)
        .join(counts, true())
        .where(or_(counts.c.prefix_matches == 0, matches.c.prefix_match))
        .order_by(*_catalog_order(matches, sort, q))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .subquery("catalog_page")
    )
    total = case(
        (counts.c.prefix_matches > 0, counts.c.prefix_matches),
        else_=counts.c.all_matches,
    )
    # Keep the count even when the requested page has no rows.
    stmt = (
        select(
            page_rows,
            Category.name.label("category_name"),
            Category.parent_id.label("category_parent_id"),
            total.label("total_items"),
        )
        .select_from(counts.outerjoin(page_rows, true()))
        .outerjoin(Category, Category.id == page_rows.c.category_id)
        .order_by(*_catalog_order(page_rows, sort, q))
    )
    rows = db.execute(stmt).all()
    return [row for row in rows if row.product_id is not None], rows[0].total_items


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
    """Return (rows, total). Each row is a dict ready for ``ProductSummary``.

    Without a store filter this is a page of ``mv_catalog_browse``; a store filter needs
    counts and prices of that store only, so those are aggregated from its listings.
    """
    cat = cb if retailer_id is None else _store_catalog(retailer_id)
    where = _catalog_filters(
        cat, q=q, category_id=category_id, brand=brand, min_price=min_price, max_price=max_price, in_stock=in_stock
    )
    prefix_filters = _catalog_prefix_filters(cat, q)
    if prefix_filters:
        rows, total = _text_search_page(
            db, cat, where, prefix_filters, q=q, sort=sort, page=page, page_size=page_size,
        )
    else:
        page_stmt = (
            select(cat, Category.name.label("category_name"), Category.parent_id.label("category_parent_id"))
            .select_from(cat)
            .outerjoin(Category, Category.id == cat.c.category_id)
            .where(*where)
            .order_by(*_catalog_order(cat, sort))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = db.execute(page_stmt).all()
        total = db.scalar(select(func.count()).select_from(cat).where(*where)) or 0

    variants = {}
    if rows:
        ids = [r.product_id for r in rows]
        variants = dict(db.execute(select(cp.c.id, cp.c.variant).where(cp.c.id.in_(ids))).all())
    items = [_summary_dict(r) for r in rows]
    for item in items:
        item["variant"] = variants.get(item["product_id"])
    return items, int(total)


def canonical_ids(db: Session, product_ids: list[int]) -> dict[int, int]:
    """Map every id to its canonical product id (itself when not superseded)."""
    resolved = {i: i for i in product_ids}
    if product_ids:
        rows = db.execute(select(pcm.c.original_product_id, pcm.c.canonical_product_id).where(pcm.c.original_product_id.in_(product_ids))).all()
        resolved.update({old: new for old, new in rows})
    return resolved


def summaries_by_id(db: Session, product_ids: list[int]) -> dict[int, dict]:
    """``ProductSummary`` dicts keyed by the *requested* id, for favorites and alerts."""
    if not product_ids:
        return {}
    resolved = canonical_ids(db, product_ids)
    canonical = set(resolved.values())
    rows = db.execute(_summary_select(*listing_summary(product_ids=canonical)).where(cp.c.id.in_(canonical))).all()
    by_canonical = {r.product_id: _summary_dict(r) for r in rows}
    return {i: by_canonical[c] for i, c in resolved.items() if c in by_canonical}


def get_product(db: Session, product_id: int):
    """The canonical product row for an id, following ``product_canonical_map``; None if unknown."""
    canonical = canonical_ids(db, [product_id])[product_id]
    return db.execute(_summary_select(*listing_summary(product_ids=[canonical])).where(cp.c.id == canonical)).first()


def product_offers(db: Session, product_id: int) -> list:
    retailer = func.coalesce(lp.c.retailer_id, lp.c.source_id)
    stmt = (
        select(lp, rb.c.logo_url.label("logo_url"))
        .select_from(lp.outerjoin(rb, rb.c.retailer_id == retailer))
        .where(lp.c.product_id == product_id)
        .order_by(lp.c.listing_id)
    )
    return db.execute(stmt).all()


def _offer_dict(row, lowest_id: int | None) -> dict:
    return {
        "offer_id": row.listing_id,
        "retailer": {"retailer_id": row.retailer_id or row.source_id, "name": row.retailer_name or row.source_id, "logo_url": getattr(row, "logo_url", None)},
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


def product_detail_dict(product, offers: list) -> dict:
    rows = sorted_offers(offers)
    summary = _summary_dict(product)
    summary.update(
        {
            "barcode": product.barcode,
            "image_url": product.image_url or next((o.image_url for o in offers if o.image_url), None),
            "offers": rows,
        }
    )
    return summary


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
            "retailer": {"retailer_id": o.retailer_id or o.source_id, "name": o.retailer_name or o.source_id, "logo_url": getattr(o, "logo_url", None)},
            "currency": o.currency,
            "points": by_listing[o.listing_id],
        }
        for o in offers
    ]


# ------------------------------------------------------------------ catalog


def list_categories(db: Session) -> list[dict]:
    count_sq = select(cp.c.category_id, func.count(cp.c.id).label("n")).group_by(cp.c.category_id).subquery()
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
        select(cp.c.brand, func.count(cp.c.id)).where(cp.c.brand.isnot(None)).group_by(cp.c.brand).order_by(cp.c.brand)
    ).all()
    return [{"name": brand, "product_count": int(n)} for brand, n in rows]


def list_retailers(db: Session) -> list[dict]:
    retailer = func.coalesce(lp.c.retailer_id, lp.c.source_id)
    name = func.max(func.coalesce(lp.c.retailer_name, lp.c.source_id))
    rows = db.execute(
        select(retailer, name, func.max(lp.c.retailer_website), func.count(lp.c.listing_id)).group_by(retailer).order_by(name)
    ).all()
    logos = dict(db.execute(
        select(rb.c.retailer_id, rb.c.logo_url)
    ).all())

    return [
        {
            "retailer_id": rid,
            "name": n,
            "website_url": site,
            "offer_count": int(c),
            "logo_url": logos.get(rid),
        }
        for rid, n, site, c in rows
    ]
