from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from .auth import require_user, require_owner
from ..errors import ApiError, NotFoundError
from ..schemas import ErrorResponse, PriceAlertIn, PriceAlertOut
from ..services import alerts as svc
from ..services import products as product_svc

router = APIRouter(prefix="/alerts", tags=["alerts"])

USER_ID = Query(description="public.users.id of the signed-in user")
NOT_FOUND = {404: {"model": ErrorResponse}}


class ActiveIn(BaseModel):
    is_active: bool


def _load_alert(db: Session, user_id: UUID, alert_id: int):
    alert = svc.get_alert(db, user_id, alert_id)
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found")
    return alert


@router.get("", response_model=list[PriceAlertOut], summary="Price alerts of a user, newest first")
def list_alerts(
    user_id: Annotated[UUID, USER_ID], active_only: bool = False, db: Session = Depends(get_db), actor: dict = Depends(require_user)
) -> list[PriceAlertOut]:
    user_id = require_owner(actor, user_id)
    return [PriceAlertOut.model_validate(a) for a in svc.list_alerts(db, user_id, active_only=active_only)]


@router.post(
    "",
    response_model=PriceAlertOut,
    status_code=status.HTTP_201_CREATED,
    responses=NOT_FOUND,
    summary="Create a price alert for a product or one of its offers",
)
def create_alert(body: PriceAlertIn, db: Session = Depends(get_db), actor: dict = Depends(require_user)) -> PriceAlertOut:
    user_id = require_owner(actor, body.user_id)
    product = product_svc.get_product(db, body.product_id)
    if product is None:
        raise NotFoundError(f"Product {body.product_id} not found")
    if body.listing_id is not None:
        offers = {o.listing_id for o in product_svc.product_offers(db, product.product_id)}
        if body.listing_id not in offers:
            raise ApiError(
                f"Offer {body.listing_id} does not belong to product {body.product_id}",
                code="validation_error",
                status_code=422,
                details=[{"field": "listing_id", "in": "body", "message": "not an offer of this product"}],
            )
    alert = svc.create_alert(
        db, user_id, product.product_id, body.target_price, listing_id=body.listing_id, currency=body.currency
    )
    return PriceAlertOut.model_validate(alert)


@router.patch("/{alert_id}", response_model=PriceAlertOut, responses=NOT_FOUND, summary="Pause or resume an alert")
def set_active(
    alert_id: Annotated[int, Path(ge=1)],
    body: ActiveIn,
    user_id: Annotated[UUID, USER_ID],
    db: Session = Depends(get_db), actor: dict = Depends(require_user),
) -> PriceAlertOut:
    user_id = require_owner(actor, user_id)
    return PriceAlertOut.model_validate(svc.set_active(db, _load_alert(db, user_id, alert_id), body.is_active))


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND, summary="Delete an alert")
def delete_alert(
    alert_id: Annotated[int, Path(ge=1)], user_id: Annotated[UUID, USER_ID], db: Session = Depends(get_db), actor: dict = Depends(require_user)
) -> None:
    user_id = require_owner(actor, user_id)
    svc.delete_alert(db, _load_alert(db, user_id, alert_id))
