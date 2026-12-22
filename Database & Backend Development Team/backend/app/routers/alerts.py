from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import NotFoundError
from ..schemas import ErrorResponse, PriceAlertIn, PriceAlertOut
from ..services import alerts as svc
from ..services import products as product_svc

router = APIRouter(prefix="/alerts", tags=["alerts"])

USER_KEY = Query(min_length=1, max_length=64, description="Anonymous id kept by the browser")
NOT_FOUND = {404: {"model": ErrorResponse}}


class AlertUpdate(BaseModel):
    is_active: bool
    target_price: Decimal | None = Field(default=None, gt=0)


def _load_alert(db: Session, user_key: str, alert_id: int):
    alert = svc.get_alert(db, user_key, alert_id)
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found")
    return alert


@router.get("", response_model=list[PriceAlertOut], summary="Price alerts of a user, newest first")
def list_alerts(
    user_key: Annotated[str, USER_KEY], active_only: bool = False, db: Session = Depends(get_db)
) -> list[PriceAlertOut]:
    return [PriceAlertOut.model_validate(a) for a in svc.list_alerts(db, user_key, active_only=active_only)]


@router.post(
    "",
    response_model=PriceAlertOut,
    status_code=status.HTTP_201_CREATED,
    responses=NOT_FOUND,
    summary="Create a price alert for a product",
)
def create_alert(body: PriceAlertIn, db: Session = Depends(get_db)) -> PriceAlertOut:
    if product_svc.get_product(db, body.product_id) is None:
        raise NotFoundError(f"Product {body.product_id} not found")
    return PriceAlertOut.model_validate(svc.create_alert(db, body.user_key, body.product_id, body.target_price))


@router.patch("/{alert_id}", response_model=PriceAlertOut, responses=NOT_FOUND, summary="Update alert activity or target price")
def set_active(
    alert_id: Annotated[int, Path(ge=1)],
    body: AlertUpdate,
    user_key: Annotated[str, USER_KEY],
    db: Session = Depends(get_db),
) -> PriceAlertOut:
    alert = _load_alert(db, user_key, alert_id)
    return PriceAlertOut.model_validate(svc.update_alert(db, alert, body.is_active, body.target_price))


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND, summary="Delete an alert")
def delete_alert(
    alert_id: Annotated[int, Path(ge=1)], user_key: Annotated[str, USER_KEY], db: Session = Depends(get_db)
) -> None:
    svc.delete_alert(db, _load_alert(db, user_key, alert_id))
