"""The shared inflation catalog through ``v_inflation_classified_catalog``.

Records are keyed by ``raw_product_id`` (with their two-digit ``raw_category``).
A record may be linked to a core listing (``integration_status = core_linked``)
or stand alone (``raw_only``). Prices are historical observations read from
``v_inflation_price_history``; the latest one is fetched for the current page only.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import Select, func, or_, select, tuple_
from sqlalchemy.orm import Session

from ..views import inflation_catalog as ic
from ..views import inflation_price_history as ih
from .products import category_subtree


def _latest_prices(db: Session, rows) -> dict[tuple[int, str], tuple]:
    keys = [(r.raw_product_id, r.raw_category) for r in rows]
    if not keys:
        return {}
    latest = (
        select(ih.c.raw_product_id, ih.c.raw_category, func.max(ih.c.price_date).label("price_date"))
        .where(tuple_(ih.c.raw_product_id, ih.c.raw_category).in_(keys))
        .group_by(ih.c.raw_product_id, ih.c.raw_category)
        .subquery()
    )
    priced = db.execute(
        select(ih.c.raw_product_id, ih.c.raw_category, ih.c.price_date, func.min(ih.c.price).label("price"))
        .join(
            latest,
            (latest.c.raw_product_id == ih.c.raw_product_id)
            & (latest.c.raw_category == ih.c.raw_category)
            & (latest.c.price_date == ih.c.price_date),
        )
        .group_by(ih.c.raw_product_id, ih.c.raw_category, ih.c.price_date)
    ).all()
    return {(r.raw_product_id, r.raw_category): (r.price, r.price_date) for r in priced}


def _item_dict(row, latest: tuple | None) -> dict:
    price = None
    if latest:
        amount, price_date = latest
        price = {"price": amount, "price_date": price_date, "price_age_days": (date.today() - price_date).days}
    category = None
    if row.category_id is not None:
        category = {"category_id": row.category_id, "name": row.category_name, "slug": row.category_slug}
    return {
        "raw_product_id": row.raw_product_id,
        "raw_category": row.raw_category,
        "retailer": {"retailer_id": row.retailer_id or row.source_id, "name": row.retailer_name or row.retailer_id or row.source_id},
        "product_name": row.product_name,
        "product_key": row.product_key,
        "variant_key": row.variant_key,
        "brand": row.brand,
        "pack": {"qty": row.pack_qty, "unit": row.pack_unit},
        "coicop_code": row.coicop_code,
        "category": category,
        "classification_status": row.classification_status,
        "integration_status": row.integration_status,
        "listing_id": row.listing_id,
        "product_id": row.product_id,
        "first_seen": row.first_seen,
        "last_seen": row.last_seen,
        "latest_price": price,
    }


def _apply_filters(
    stmt: Select,
    *,
    q: str | None,
    category_id: int | None,
    retailer_id: str | None,
    raw_category: str | None,
    brand: str | None,
    integration_status: str | None,
    classification_status: str | None,
) -> Select:
    if q:
        for token in q.strip().split():
            pattern = f"%{token}%"
            stmt = stmt.where(or_(ic.c.product_name.ilike(pattern), ic.c.brand.ilike(pattern), ic.c.product_key.ilike(pattern)))
    if category_id is not None:
        stmt = stmt.where(ic.c.category_id.in_(category_subtree(category_id)))
    if retailer_id is not None:
        stmt = stmt.where(ic.c.retailer_id == retailer_id)
    if raw_category is not None:
        stmt = stmt.where(ic.c.raw_category == raw_category)
    if brand is not None:
        stmt = stmt.where(func.lower(ic.c.brand) == brand.strip().lower())
    if integration_status is not None:
        stmt = stmt.where(ic.c.integration_status == integration_status)
    if classification_status is not None:
        stmt = stmt.where(ic.c.classification_status == classification_status)
    return stmt


def search_catalog(db: Session, *, page: int, page_size: int, **filters) -> tuple[list[dict], int]:
    base = _apply_filters(select(ic), **filters)
    page_stmt = base.add_columns(func.count().over().label("total")).order_by(ic.c.product_name, ic.c.raw_product_id)
    rows = db.execute(page_stmt.offset((page - 1) * page_size).limit(page_size)).all()
    total = rows[0].total if rows else db.scalar(select(func.count()).select_from(base.subquery())) or 0
    latest = _latest_prices(db, rows)
    return [_item_dict(r, latest.get((r.raw_product_id, r.raw_category))) for r in rows], int(total)


def get_item(db: Session, raw_product_id: int) -> dict | None:
    row = db.execute(select(ic).where(ic.c.raw_product_id == raw_product_id).order_by(ic.c.raw_category)).first()
    if row is None:
        return None
    latest = _latest_prices(db, [row])
    return _item_dict(row, latest.get((row.raw_product_id, row.raw_category)))


def price_history(db: Session, raw_product_id: int, raw_category: str | None, *, days: int) -> list[dict]:
    since = date.today() - timedelta(days=days)
    stmt = select(ih.c.price_date, func.min(ih.c.price).label("price")).where(
        ih.c.raw_product_id == raw_product_id, ih.c.price_date >= since, ih.c.price_date <= date.today()
    )
    if raw_category is not None:
        stmt = stmt.where(ih.c.raw_category == raw_category)
    rows = db.execute(stmt.group_by(ih.c.price_date).order_by(ih.c.price_date)).all()
    return [{"recorded_at": r.price_date, "price": r.price} for r in rows]
