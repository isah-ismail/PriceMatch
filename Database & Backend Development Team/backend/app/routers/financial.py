from enum import Enum
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..errors import NotFoundError
from ..schemas import (
    ErrorResponse,
    FinancialComparisonOut,
    FinancialFeeHistory,
    FinancialProviderOut,
    FinancialServiceDetail,
    FinancialServiceOut,
    Page,
    PageMeta,
)
from ..services import financial as svc

router = APIRouter(prefix="/financial", tags=["financial services"])

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Service not found"}}
VALIDATION = {422: {"model": ErrorResponse, "description": "Invalid query parameters"}}


class FeeSort(str, Enum):
    fee_asc = "fee_asc"
    fee_desc = "fee_desc"
    name_asc = "name_asc"


def _load_service(db: Session, service_id: int) -> dict:
    service = svc.get_service(db, service_id)
    if service is None:
        raise NotFoundError(f"Financial service {service_id} not found")
    return service


@router.get(
    "/services",
    response_model=Page[FinancialServiceOut],
    responses=VALIDATION,
    summary="Search financial services (annual card fees)",
    description=(
        "Each service carries its latest recorded fee observation (`fee`), which may be missing. "
        "Zero fees are valid; `fee.currency` is null when unknown. Default sort is cheapest first, unpriced last."
    ),
)
def search_services(
    q: Annotated[str | None, Query(max_length=200, description="Words to match in the service or card name")] = None,
    retailer_id: Annotated[str | None, Query(min_length=1, max_length=64, description="Provider, e.g. `akbank`")] = None,
    fee_type: Annotated[str | None, Query(description="annual_card_fee | club_membership_fee")] = None,
    card_role: Annotated[str | None, Query(description="primary | supplementary | not_applicable")] = None,
    fee_period: Annotated[str | None, Query(description="first_year | subsequent_years | unspecified")] = None,
    currency: Annotated[str | None, Query(min_length=3, max_length=3)] = None,
    quality_status: Annotated[str | None, Query(description="e.g. `clean`")] = None,
    max_fee: Annotated[float | None, Query(ge=0)] = None,
    sort: FeeSort = FeeSort.fee_asc,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int | None, Query(ge=1)] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Page[FinancialServiceOut]:
    size = min(page_size or settings.default_page_size, settings.max_page_size)
    items, total = svc.search_services(
        db,
        page=page,
        page_size=size,
        sort=sort.value,
        q=q,
        retailer_id=retailer_id,
        fee_type=fee_type,
        card_role=card_role,
        fee_period=fee_period,
        currency=currency,
        quality_status=quality_status,
        max_fee=max_fee,
    )
    total_pages = (total + size - 1) // size if total else 0
    return Page[FinancialServiceOut](
        items=[FinancialServiceOut.model_validate(i) for i in items],
        meta=PageMeta(
            page=page, page_size=size, total_items=total, total_pages=total_pages,
            has_next=page < total_pages, has_prev=page > 1 and total_pages > 0,
        ),
    )


@router.get("/providers", response_model=list[FinancialProviderOut], summary="Providers (banks) with service counts")
def providers(db: Session = Depends(get_db)) -> list[FinancialProviderOut]:
    return [FinancialProviderOut.model_validate(p) for p in svc.list_providers(db)]


@router.get(
    "/services/{service_id}",
    response_model=FinancialServiceDetail,
    responses={**NOT_FOUND, **VALIDATION},
    summary="One service with its latest fee and comparison candidates",
)
def get_service(service_id: Annotated[int, Path(ge=1)], db: Session = Depends(get_db)) -> FinancialServiceDetail:
    service = _load_service(db, service_id)
    service["comparisons"] = svc.comparisons(db, service_id, decision=None, passes_checks=None)
    return FinancialServiceDetail.model_validate(service)


@router.get(
    "/services/{service_id}/history",
    response_model=FinancialFeeHistory,
    responses={**NOT_FOUND, **VALIDATION},
    summary="Recorded fee observations of a service",
)
def fee_history(
    service_id: Annotated[int, Path(ge=1)],
    days: Annotated[int, Query(ge=1, le=730)] = 365,
    db: Session = Depends(get_db),
) -> FinancialFeeHistory:
    _load_service(db, service_id)
    return FinancialFeeHistory.model_validate(
        {"service_id": service_id, "days": days, "points": svc.fee_history(db, service_id, days=days)}
    )


@router.get(
    "/services/{service_id}/comparisons",
    response_model=list[FinancialComparisonOut],
    responses={**NOT_FOUND, **VALIDATION},
    summary="Comparison candidates for a service (not verified equivalents)",
)
def service_comparisons(
    service_id: Annotated[int, Path(ge=1)],
    decision: Annotated[str | None, Query(description="e.g. `comparable_service`")] = None,
    passes_checks: Annotated[bool | None, Query(description="Only candidates that pass / fail the basic fee checks")] = None,
    db: Session = Depends(get_db),
) -> list[FinancialComparisonOut]:
    _load_service(db, service_id)
    return [FinancialComparisonOut.model_validate(c) for c in svc.comparisons(db, service_id, decision=decision, passes_checks=passes_checks)]
