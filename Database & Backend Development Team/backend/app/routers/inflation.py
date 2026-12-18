from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import NotFoundError
from ..schemas import ErrorResponse, InflationHistory, InflationItemOut, Page, PageMeta
from ..services import inflation as svc

router = APIRouter(prefix="/inflation", tags=["inflation catalog"])

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Record not found"}}
VALIDATION = {422: {"model": ErrorResponse, "description": "Invalid query parameters"}}


def _load_item(db: Session, raw_product_id: int) -> dict:
    item = svc.get_item(db, raw_product_id)
    if item is None:
        raise NotFoundError(f"Inflation record {raw_product_id} not found")
    return item


@router.get(
    "/catalog",
    response_model=Page[InflationItemOut],
    responses=VALIDATION,
    summary="Browse the shared inflation catalog",
    description=(
        "Source-backed records of the inflation study (about 500k), keyed by `raw_product_id`. "
        "Each carries its latest recorded price observation when one exists. `raw_product_id` is not a product id "
        "and cannot be used with favorites or alerts; linked records expose the core `product_id` and `listing_id`."
    ),
)
def browse_catalog(
    q: Annotated[str | None, Query(max_length=200, description="Words to match in name, brand or product key")] = None,
    category_id: Annotated[int | None, Query(ge=1, description="Mapped PriceMatch category and all its sub-categories")] = None,
    retailer_id: Annotated[str | None, Query(min_length=1, max_length=64)] = None,
    raw_category: Annotated[str | None, Query(min_length=2, max_length=2, description="Two-digit source division, e.g. `01`")] = None,
    brand: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    integration_status: Annotated[str | None, Query(description="core_linked | raw_only")] = None,
    classification_status: Annotated[str | None, Query(description="coicop_mapped | missing_coicop | unmapped_coicop")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int | None, Query(ge=1)] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Page[InflationItemOut]:
    size = min(page_size or settings.default_page_size, settings.max_page_size)
    items, total = svc.search_catalog(
        db,
        page=page,
        page_size=size,
        q=q,
        category_id=category_id,
        retailer_id=retailer_id,
        raw_category=raw_category,
        brand=brand,
        integration_status=integration_status,
        classification_status=classification_status,
    )
    total_pages = (total + size - 1) // size if total else 0
    return Page[InflationItemOut](
        items=[InflationItemOut.model_validate(i) for i in items],
        meta=PageMeta(
            page=page, page_size=size, total_items=total, total_pages=total_pages,
            has_next=page < total_pages, has_prev=page > 1 and total_pages > 0,
        ),
    )


@router.get(
    "/catalog/{raw_product_id}",
    response_model=InflationItemOut,
    responses={**NOT_FOUND, **VALIDATION},
    summary="One inflation record with its latest recorded price",
)
def get_item(raw_product_id: Annotated[int, Path(ge=1)], db: Session = Depends(get_db)) -> InflationItemOut:
    return InflationItemOut.model_validate(_load_item(db, raw_product_id))


@router.get(
    "/catalog/{raw_product_id}/history",
    response_model=InflationHistory,
    responses={**NOT_FOUND, **VALIDATION},
    summary="Recorded price observations of an inflation record",
)
def history(
    raw_product_id: Annotated[int, Path(ge=1)],
    days: Annotated[int, Query(ge=1, le=730)] = 30,
    db: Session = Depends(get_db),
) -> InflationHistory:
    item = _load_item(db, raw_product_id)
    points = svc.price_history(db, raw_product_id, item["raw_category"], days=days)
    return InflationHistory.model_validate({"raw_product_id": raw_product_id, "days": days, "points": points})
