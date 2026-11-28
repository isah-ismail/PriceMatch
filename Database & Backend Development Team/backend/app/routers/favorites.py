from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import NotFoundError
from ..schemas import ErrorResponse, FavoriteIn, FavoriteOut
from ..services import favorites as svc
from ..services import products as product_svc

router = APIRouter(prefix="/favorites", tags=["favorites"])

USER_KEY = Query(min_length=1, max_length=64, description="Anonymous id kept by the browser")
NOT_FOUND = {404: {"model": ErrorResponse}}


@router.get("", response_model=list[FavoriteOut], summary="Favorite products of a user, newest first")
def list_favorites(user_key: Annotated[str, USER_KEY], db: Session = Depends(get_db)) -> list[FavoriteOut]:
    return [FavoriteOut.model_validate(f) for f in svc.list_favorites(db, user_key)]


@router.post(
    "",
    response_model=FavoriteOut,
    status_code=status.HTTP_201_CREATED,
    responses=NOT_FOUND,
    summary="Add a product to favorites (200 if it was already there)",
)
def add_favorite(body: FavoriteIn, response: Response, db: Session = Depends(get_db)) -> FavoriteOut:
    if product_svc.get_product(db, body.product_id) is None:
        raise NotFoundError(f"Product {body.product_id} not found")
    favorite, created = svc.add_favorite(db, body.user_key, body.product_id)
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
    product_id: Annotated[int, Path(ge=1)], user_key: Annotated[str, USER_KEY], db: Session = Depends(get_db)
) -> None:
    if not svc.remove_favorite(db, user_key, product_id):
        raise NotFoundError(f"Product {product_id} is not in favorites")
