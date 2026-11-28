"""Favorites: a browser-generated ``user_key`` marks products it wants to follow."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Favorite
from . import products as product_svc


def _serialize(db: Session, favorites: list[Favorite]) -> list[dict]:
    summaries = product_svc.summaries_by_id(db, [f.product_id for f in favorites])
    return [
        {"favorite_id": f.favorite_id, "created_at": f.created_at, "product": summaries[f.product_id]}
        for f in favorites
    ]


def list_favorites(db: Session, user_key: str) -> list[dict]:
    rows = db.scalars(
        select(Favorite).where(Favorite.user_key == user_key).order_by(Favorite.created_at.desc(), Favorite.favorite_id.desc())
    ).all()
    return _serialize(db, list(rows))


def get_favorite(db: Session, user_key: str, product_id: int) -> Favorite | None:
    return db.scalar(select(Favorite).where(Favorite.user_key == user_key, Favorite.product_id == product_id))


def add_favorite(db: Session, user_key: str, product_id: int) -> tuple[dict, bool]:
    """Return (favorite, created). Adding the same product twice is not an error."""
    favorite = get_favorite(db, user_key, product_id)
    created = favorite is None
    if created:
        favorite = Favorite(user_key=user_key, product_id=product_id)
        db.add(favorite)
        db.commit()
        db.refresh(favorite)
    return _serialize(db, [favorite])[0], created


def remove_favorite(db: Session, user_key: str, product_id: int) -> bool:
    favorite = get_favorite(db, user_key, product_id)
    if favorite is None:
        return False
    db.delete(favorite)
    db.commit()
    return True
