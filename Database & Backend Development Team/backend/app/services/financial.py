"""Financial services (annual card fees) from the ``v_financial_*`` views.

Service ids are catalog ids of their own, unrelated to product ids. A fee is the
latest recorded observation and may be missing; zero is a valid fee; the
currency may be unknown. Comparisons are candidates produced by the matching
team, never verified equivalents: ``decision`` and ``passes_basic_fee_checks``
are passed through so the frontend can label them.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session

from ..views import financial_comparisons as fc
from ..views import financial_fee_history as fh
from ..views import financial_latest_fees as fl


def _service_dict(row) -> dict:
    fee = None
    if row.observation_id is not None:
        fee = {
            "amount": row.fee_amount,
            "currency": row.currency,
            "currency_source": row.currency_source,
            "is_zero_fee": bool(row.is_zero_fee),
            "observation_date": row.observation_date,
            "fee_age_days": (date.today() - row.observation_date).days if row.observation_date else None,
        }
    return {
        "service_id": row.service_id,
        "provider": {"retailer_id": row.retailer_id, "name": row.provider_name or row.retailer_id},
        "name": row.service_name,
        "original_name": row.original_name,
        "card_name": row.card_name,
        "service_type": row.service_type,
        "service_variant": row.service_variant,
        "fee_type": row.fee_type,
        "card_role": row.card_role,
        "fee_period": row.fee_period,
        "category_id": row.category_id,
        "quality_status": row.quality_status,
        "review_reason": row.review_reason,
        "application_status": row.application_status,
        "product_url": row.product_url,
        "fee": fee,
    }


def _apply_filters(
    stmt: Select,
    *,
    q: str | None,
    retailer_id: str | None,
    fee_type: str | None,
    card_role: str | None,
    fee_period: str | None,
    currency: str | None,
    quality_status: str | None,
    max_fee: float | None,
) -> Select:
    if q:
        for token in q.strip().split():
            pattern = f"%{token}%"
            stmt = stmt.where(or_(fl.c.service_name.ilike(pattern), fl.c.original_name.ilike(pattern), fl.c.card_name.ilike(pattern)))
    if retailer_id is not None:
        stmt = stmt.where(fl.c.retailer_id == retailer_id)
    if fee_type is not None:
        stmt = stmt.where(fl.c.fee_type == fee_type)
    if card_role is not None:
        stmt = stmt.where(fl.c.card_role == card_role)
    if fee_period is not None:
        stmt = stmt.where(fl.c.fee_period == fee_period)
    if currency is not None:
        stmt = stmt.where(fl.c.currency == currency.upper())
    if quality_status is not None:
        stmt = stmt.where(fl.c.quality_status == quality_status)
    if max_fee is not None:
        stmt = stmt.where(fl.c.fee_amount <= max_fee)
    return stmt


def search_services(db: Session, *, page: int, page_size: int, sort: str = "fee_asc", **filters) -> tuple[list[dict], int]:
    base = _apply_filters(select(fl), **filters)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0

    no_fee_last = case((fl.c.fee_amount.is_(None), 1), else_=0)
    if sort == "fee_desc":
        order = [no_fee_last, fl.c.fee_amount.desc()]
    elif sort == "name_asc":
        order = [fl.c.service_name.asc()]
    else:
        order = [no_fee_last, fl.c.fee_amount.asc()]
    order += [fl.c.provider_name.asc(), fl.c.service_id.asc()]

    rows = db.execute(base.order_by(*order).offset((page - 1) * page_size).limit(page_size)).all()
    return [_service_dict(r) for r in rows], int(total)


def get_service(db: Session, service_id: int) -> dict | None:
    row = db.execute(select(fl).where(fl.c.service_id == service_id)).first()
    return _service_dict(row) if row else None


def fee_history(db: Session, service_id: int, *, days: int) -> list[dict]:
    since = date.today() - timedelta(days=days)
    rows = db.execute(
        select(fh.c.observation_date, fh.c.fee_amount, fh.c.currency, fh.c.currency_source, fh.c.is_zero_fee)
        .where(fh.c.service_id == service_id, fh.c.observation_date >= since)
        .order_by(fh.c.observation_date, fh.c.observation_id)
    ).all()
    return [
        {
            "recorded_at": r.observation_date,
            "amount": r.fee_amount,
            "currency": r.currency,
            "currency_source": r.currency_source,
            "is_zero_fee": bool(r.is_zero_fee),
        }
        for r in rows
    ]


def comparisons(db: Session, service_id: int, *, decision: str | None, passes_checks: bool | None) -> list[dict]:
    """Comparison candidates of one service, each seen from that service's side."""
    stmt = select(fc).where(or_(fc.c.service_a_id == service_id, fc.c.service_b_id == service_id))
    if decision is not None:
        stmt = stmt.where(fc.c.decision == decision)
    if passes_checks is not None:
        stmt = stmt.where(fc.c.passes_basic_fee_checks.is_(passes_checks))
    rows = db.execute(stmt.order_by(fc.c.passes_basic_fee_checks.desc(), fc.c.normalized_similarity_score.desc(), fc.c.comparison_id)).all()

    out = []
    for r in rows:
        other = "b" if r.service_a_id == service_id else "a"
        out.append(
            {
                "comparison_id": r.comparison_id,
                "other_service": {
                    "service_id": getattr(r, f"service_{other}_id"),
                    "provider_name": getattr(r, f"provider_{other}"),
                    "name": getattr(r, f"service_{other}"),
                    "card_role": getattr(r, f"card_role_{other}"),
                    "fee_period": getattr(r, f"fee_period_{other}"),
                    "quality_status": getattr(r, f"quality_{other}"),
                    "fee": {
                        "amount": getattr(r, f"latest_fee_{other}"),
                        "currency": getattr(r, f"currency_{other}"),
                        "observation_date": getattr(r, f"observation_date_{other}"),
                    },
                },
                "similarity": round(r.normalized_similarity_score, 4) if r.normalized_similarity_score is not None else None,
                "decision": r.decision,
                "passes_basic_fee_checks": bool(r.passes_basic_fee_checks),
            }
        )
    return out


def list_providers(db: Session) -> list[dict]:
    rows = db.execute(
        select(fl.c.retailer_id, func.max(fl.c.provider_name), func.count(fl.c.service_id))
        .group_by(fl.c.retailer_id)
        .order_by(func.max(fl.c.provider_name))
    ).all()
    return [{"retailer_id": rid, "name": name or rid, "service_count": int(n)} for rid, name, n in rows]
