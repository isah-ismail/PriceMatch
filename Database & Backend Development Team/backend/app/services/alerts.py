"""Price alerts: ``pricematch.price_alerts`` + ``alert_events``.

An alert is evaluated every time it is read. It watches the product's lowest
price, or one listing's latest price when ``listing_id`` is set. The first time
a price observation satisfies the target, one ``alert_events`` row is written
for that observation date (the table forbids duplicates per alert and date).
Delivery of the events is not implemented yet; they stay ``pending``.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AlertEvent, PriceAlert
from ..views import latest_prices as lp
from . import products as product_svc
from .favorites import commit_for_user


def _watched_prices(db: Session, alerts: list[PriceAlert]):
    """(price, price_date) per alert id (the listing's latest price or the product's lowest) and the summaries."""
    summaries = product_svc.summaries_by_id(db, [a.product_id for a in alerts])
    listing_ids = [a.listing_id for a in alerts if a.listing_id is not None]
    by_listing = {}
    if listing_ids:
        rows = db.execute(select(lp.c.listing_id, lp.c.latest_price, lp.c.price_date).where(lp.c.listing_id.in_(listing_ids))).all()
        by_listing = {r.listing_id: (r.latest_price, r.price_date) for r in rows}
    watched = {}
    for a in alerts:
        if a.listing_id is not None:
            watched[a.id] = by_listing.get(a.listing_id, (None, None))
        else:
            s = summaries[a.product_id]
            watched[a.id] = (s["lowest_price"], s["price_date"])
    return watched, summaries


def _record_event(db: Session, alert: PriceAlert, price: Decimal, price_date: date) -> None:
    exists = db.scalar(select(AlertEvent.id).where(AlertEvent.alert_id == alert.id, AlertEvent.price_date == price_date))
    if exists:
        return
    db.add(AlertEvent(alert_id=alert.id, observed_price=price, price_date=price_date))
    alert.last_triggered_at = datetime.now(timezone.utc)
    db.commit()


def _serialize(db: Session, alerts: list[PriceAlert]) -> list[dict]:
    watched, summaries = _watched_prices(db, alerts)
    rows = []
    for a in alerts:
        price, price_date = watched[a.id]
        triggered = a.is_active and price is not None and price <= a.target_price
        if triggered and price_date is not None:
            _record_event(db, a, price, price_date)
        rows.append(
            {
                "alert_id": a.id,
                "listing_id": a.listing_id,
                "target_price": a.target_price,
                "currency": a.currency,
                "is_active": a.is_active,
                "triggered": triggered,
                "observed_price": price,
                "last_triggered_at": a.last_triggered_at,
                "created_at": a.created_at,
                "product": summaries[a.product_id],
            }
        )
    return rows


def list_alerts(db: Session, user_id: UUID, *, active_only: bool = False) -> list[dict]:
    stmt = select(PriceAlert).where(PriceAlert.user_id == user_id)
    if active_only:
        stmt = stmt.where(PriceAlert.is_active.is_(True))
    rows = db.scalars(stmt.order_by(PriceAlert.created_at.desc(), PriceAlert.id.desc())).all()
    return _serialize(db, list(rows))


def get_alert(db: Session, user_id: UUID, alert_id: int) -> PriceAlert | None:
    return db.scalar(select(PriceAlert).where(PriceAlert.id == alert_id, PriceAlert.user_id == user_id))


def create_alert(
    db: Session, user_id: UUID, product_id: int, target_price: Decimal, *, listing_id: int | None, currency: str
) -> dict:
    alert = PriceAlert(user_id=user_id, product_id=product_id, listing_id=listing_id, target_price=target_price, currency=currency)
    db.add(alert)
    commit_for_user(db, user_id)
    db.refresh(alert)
    return _serialize(db, [alert])[0]


def set_active(db: Session, alert: PriceAlert, is_active: bool) -> dict:
    alert.is_active = is_active
    db.commit()
    db.refresh(alert)
    return _serialize(db, [alert])[0]


def delete_alert(db: Session, alert: PriceAlert) -> None:
    db.delete(alert)
    db.commit()
