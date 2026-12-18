from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from ..database import get_db
from .auth import require_user, require_owner
from ..errors import NotFoundError
from ..schemas import ErrorResponse, FavoriteIn, FavoriteOut
from ..services import favorites as svc
from ..services import products as product_svc

router = APIRouter(prefix="/favorites", tags=["favorites"])

USER_ID = Query(description="public.users.id of the signed-in user")
NOT_FOUND = {404: {"model": ErrorResponse}}


@router.get("", response_model=list[FavoriteOut], summary="Favorite products of a user, newest first")
def list_favorites(user_id: Annotated[UUID, USER_ID], db: Session = Depends(get_db), actor: dict = Depends(require_user)) -> list[FavoriteOut]:
    user_id = require_owner(actor, user_id)
    return [FavoriteOut.model_validate(f) for f in svc.list_favorites(db, user_id)]


@router.post(
    "",
    response_model=FavoriteOut,
    status_code=status.HTTP_201_CREATED,
    responses=NOT_FOUND,
    summary="Add a product to favorites (200 if it was already there)",
)
def add_favorite(body: FavoriteIn, response: Response, db: Session = Depends(get_db), actor: dict = Depends(require_user)) -> FavoriteOut:
    user_id = require_owner(actor, body.user_id)
    product = product_svc.get_product(db, body.product_id)
    if product is None:
        raise NotFoundError(f"Product {body.product_id} not found")
    favorite, created = svc.add_favorite(db, user_id, product.product_id)
    if not created:
        response.status_code = status.HTTP_200_OK
    return FavoriteOut.model_validate(favorite)


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
    summary="Remove a product from favorites",
)
def remove_favorite(
    product_id: Annotated[int, Path(ge=1)], user_id: Annotated[UUID, USER_ID], db: Session = Depends(get_db), actor: dict = Depends(require_user)
) -> None:
    user_id = require_owner(actor, user_id)
    canonical = product_svc.canonical_ids(db, [product_id])[product_id]
    if not svc.remove_favorite(db, user_id, canonical):
        raise NotFoundError(f"Product {product_id} is not in favorites")
