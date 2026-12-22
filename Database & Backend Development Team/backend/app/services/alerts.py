"""Price alerts: ``triggered`` is computed from the current lowest price on every read."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import PriceAlert
from . import products as product_svc


def _serialize(db: Session, alerts: list[PriceAlert]) -> list[dict]:
    summaries = product_svc.summaries_by_id(db, [a.product_id for a in alerts])
    rows = []
    for a in alerts:
        product = summaries[a.product_id]
        lowest = product["lowest_price"]
        rows.append(
            {
                "alert_id": a.alert_id,
                "target_price": a.target_price,
                "is_active": a.is_active,
                "triggered": a.is_active and lowest is not None and lowest <= a.target_price,
                "created_at": a.created_at,
                "product": product,
            }
        )
    return rows


def list_alerts(db: Session, user_key: str, *, active_only: bool = False) -> list[dict]:
    stmt = select(PriceAlert).where(PriceAlert.user_key == user_key)
    if active_only:
        stmt = stmt.where(PriceAlert.is_active.is_(True))
    rows = db.scalars(stmt.order_by(PriceAlert.created_at.desc(), PriceAlert.alert_id.desc())).all()
    return _serialize(db, list(rows))


def get_alert(db: Session, user_key: str, alert_id: int) -> PriceAlert | None:
    return db.scalar(select(PriceAlert).where(PriceAlert.alert_id == alert_id, PriceAlert.user_key == user_key))


def create_alert(db: Session, user_key: str, product_id: int, target_price: Decimal) -> dict:
    alert = PriceAlert(user_key=user_key, product_id=product_id, target_price=target_price)
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return _serialize(db, [alert])[0]


def update_alert(db: Session, alert: PriceAlert, is_active: bool, target_price: Decimal | None = None) -> dict:
    alert.is_active = is_active
    if target_price is not None:
        alert.target_price = target_price
    db.commit()
    db.refresh(alert)
    return _serialize(db, [alert])[0]


def delete_alert(db: Session, alert: PriceAlert) -> None:
    db.delete(alert)
    db.commit()
