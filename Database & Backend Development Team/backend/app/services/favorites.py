"""Favorites: ``pricematch.favorites`` keyed by (user_id, product_id)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import NotFoundError
from ..models import Favorite
from . import products as product_svc


def _serialize(db: Session, favorites: list[Favorite]) -> list[dict]:
    summaries = product_svc.summaries_by_id(db, [f.product_id for f in favorites])
    return [{"created_at": f.created_at, "product": summaries[f.product_id]} for f in favorites]


def list_favorites(db: Session, user_id: UUID) -> list[dict]:
    rows = db.scalars(
        select(Favorite).where(Favorite.user_id == user_id).order_by(Favorite.created_at.desc(), Favorite.product_id.desc())
    ).all()
    return _serialize(db, list(rows))


def get_favorite(db: Session, user_id: UUID, product_id: int) -> Favorite | None:
    return db.get(Favorite, (user_id, product_id))


def add_favorite(db: Session, user_id: UUID, product_id: int) -> tuple[dict, bool]:
    """Return (favorite, created). Adding the same product twice is not an error."""
    favorite = get_favorite(db, user_id, product_id)
    created = favorite is None
    if created:
        favorite = Favorite(user_id=user_id, product_id=product_id)
        db.add(favorite)
        commit_for_user(db, user_id)
        db.refresh(favorite)
    return _serialize(db, [favorite])[0], created


def commit_for_user(db: Session, user_id: UUID) -> None:
    """Commit; an unknown ``user_id`` fails the foreign key to ``public.users`` and becomes a 404."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "user" in str(exc.orig).lower():
            raise NotFoundError(f"User {user_id} not found") from exc
        raise


def remove_favorite(db: Session, user_id: UUID, product_id: int) -> bool:
    favorite = get_favorite(db, user_id, product_id)
    if favorite is None:
        return False
    db.delete(favorite)
    db.commit()
    return True
