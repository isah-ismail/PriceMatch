"""Pydantic request/response models = the JSON contract with the frontend (see API.md).

Field names are kept from API v1 even where the database column is called
differently (``product_id`` is ``products.id``, ``offer_id`` is ``listings.id``).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class SortOption(str, Enum):
    relevance = "relevance"
    price_asc = "price_asc"
    price_desc = "price_desc"
    name_asc = "name_asc"
    name_desc = "name_desc"


class OfferSortOption(str, Enum):
    price_asc = "price_asc"
    price_desc = "price_desc"


class StockStatus(str, Enum):
    in_stock = "in_stock"
    out_of_stock = "out_of_stock"
    unknown = "unknown"

    @classmethod
    def from_flag(cls, in_stock: bool | None) -> StockStatus:
        if in_stock is None:
            return cls.unknown
        return cls.in_stock if in_stock else cls.out_of_stock


# ---------------------------------------------------------------- shared bits


class ErrorBody(BaseModel):
    code: str
    message: str
    details: object | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class PageMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_next: bool
    has_prev: bool


class Page(BaseModel, Generic[T]):
    items: list[T]
    meta: PageMeta


# ------------------------------------------------------------------ catalog


class CategoryOut(BaseModel):
    category_id: int
    name: str
    slug: str
    parent_category_id: int | None = None
    product_count: int = 0


class BrandOut(BaseModel):
    name: str
    product_count: int = 0


class RetailerOut(BaseModel):
    logo_url: str | None = None
    retailer_id: str = Field(description="Shared retailer id, e.g. `beymen`")
    name: str
    website_url: str | None = None
    offer_count: int = 0


class RetailerRef(BaseModel):
    logo_url: str | None = None
    retailer_id: str
    name: str


class BrandRef(BaseModel):
    name: str


class CategoryRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category_id: int
    name: str
    parent_category_id: int | None = None


# ----------------------------------------------------------------- products


class OfferSpecs(BaseModel):
    brand: str | None = None
    model_code: str | None = None
    family: str | None = None
    color: str | None = None
    storage_gb: float | None = None
    ram_gb: float | None = None
    screen_size_in: float | None = None
    capacity: str | None = None
    processor: str | None = None
    connectivity: str | None = None
    is_bundle: bool | None = None


class OfferOut(BaseModel):
    offer_id: int = Field(description="listings.id")
    retailer: RetailerRef
    retailer_product_id: str | None = None
    listing_id: str = Field(description="Team 1 listing key, e.g. BEYMEN-1865304")
    retailer_product_name: str | None = None
    condition: str = Field("new", description="new | used | display | refurbished | unknown")
    product_url: str | None = Field(None, description="Null when the store page URL is unknown")
    price: Decimal | None = Field(None, description="Latest recorded price; null when none was recorded")
    price_date: date | None = Field(None, description="Observation date of `price`, not today")
    price_age_days: int | None = Field(None, description="Days between `price_date` and today")
    price_source: str | None = Field(None, description="shared_inflation | recorded_sample")
    currency: str
    in_stock: bool | None = Field(None, description="true/false, or null when the store does not say")
    stock_status: StockStatus = Field(StockStatus.unknown, description="in_stock | out_of_stock | unknown")
    last_updated: datetime | None = Field(None, description="When the listing was last seen")
    is_lowest: bool = Field(False, description="True for the cheapest priced offer that is not out of stock")
    specs: OfferSpecs = Field(default_factory=OfferSpecs)


class ProductSummary(BaseModel):
    """One search-result card."""

    product_id: int = Field(description="products.id")
    name: str
    brand: BrandRef | None = None
    category: CategoryRef | None = None
    model: str | None = None
    variant: str | None = None
    image_url: str | None = None
    lowest_price: Decimal | None = Field(None, description="Cheapest recorded price not reported out of stock; null if none")
    price_date: date | None = Field(None, description="Observation date of `lowest_price`")
    stock_status: StockStatus | None = Field(None, description="Stock of the lowest-price offer: in_stock | unknown")
    currency: str = "TRY"
    offer_count: int = 0
    retailer_count: int = 0


class ProductDetail(ProductSummary):
    barcode: str | None = None
    offers: list[OfferOut] = Field(default_factory=list, description="Sorted by price ascending, unpriced last")


class PricePoint(BaseModel):
    recorded_at: date = Field(description="Observation date")
    price: Decimal
    price_source: str | None = None


class OfferHistory(BaseModel):
    offer_id: int
    retailer: RetailerRef
    currency: str
    points: list[PricePoint]


class ProductHistory(BaseModel):
    product_id: int
    days: int
    series: list[OfferHistory]


# -------------------------------------------------------- favorites & alerts


class UserRef(BaseModel):
    user_id: UUID = Field(description="public.users.id of the signed-in user")


class FavoriteIn(UserRef):
    product_id: int = Field(ge=1)


class FavoriteOut(BaseModel):
    created_at: datetime
    product: ProductSummary


class PriceAlertIn(UserRef):
    product_id: int = Field(ge=1)
    listing_id: int | None = Field(None, ge=1, description="Watch one store's offer instead of the product's lowest price")
    target_price: Decimal = Field(gt=0, description="Trigger when the watched price is at or below this")
    currency: str = Field("TRY", min_length=3, max_length=3)


class PriceAlertOut(BaseModel):
    alert_id: int
    listing_id: int | None = None
    target_price: Decimal
    currency: str
    is_active: bool
    triggered: bool = Field(description="Watched price is at or below target_price right now")
    observed_price: Decimal | None = Field(None, description="The price the alert was evaluated against")
    last_triggered_at: datetime | None = None
    created_at: datetime
    product: ProductSummary


# --------------------------------------------------------- financial services


class FeeObservation(BaseModel):
    amount: Decimal = Field(description="Latest recorded fee; 0 is a valid fee")
    currency: str | None = Field(None, description="ISO code or null when the source did not say")
    currency_source: str | None = Field(None, description="recorded_currency | explicit_source_name | unknown")
    is_zero_fee: bool
    observation_date: date
    fee_age_days: int | None = None


class ProviderRef(BaseModel):
    retailer_id: str
    name: str


class FinancialServiceOut(BaseModel):
    service_id: int = Field(description="Financial catalog id, unrelated to product ids")
    provider: ProviderRef
    name: str
    original_name: str | None = None
    card_name: str | None = None
    service_type: str | None = None
    service_variant: str | None = None
    fee_type: str | None = Field(None, description="annual_card_fee | club_membership_fee")
    card_role: str | None = Field(None, description="primary | supplementary | not_applicable")
    fee_period: str | None = Field(None, description="first_year | subsequent_years | unspecified")
    category_id: int | None = None
    quality_status: str | None = None
    review_reason: str | None = None
    application_status: str | None = Field(None, description="closed | unknown")
    product_url: str | None = None
    fee: FeeObservation | None = Field(None, description="Null when no fee was recorded")


class ComparedFee(BaseModel):
    amount: Decimal | None = None
    currency: str | None = None
    observation_date: date | None = None


class ComparedService(BaseModel):
    service_id: int
    provider_name: str | None = None
    name: str | None = None
    card_role: str | None = None
    fee_period: str | None = None
    quality_status: str | None = None
    fee: ComparedFee


class FinancialComparisonOut(BaseModel):
    comparison_id: int
    other_service: ComparedService
    similarity: Decimal | None = Field(None, description="0..1")
    decision: str | None = Field(None, description="Matching team's label, e.g. comparable_service; a candidate, not a verified match")
    passes_basic_fee_checks: bool = Field(description="Same fee type, card role, period and currency on both sides")


class FinancialServiceDetail(FinancialServiceOut):
    comparisons: list[FinancialComparisonOut] = Field(default_factory=list, description="Candidates, best first")


class FeePoint(BaseModel):
    recorded_at: date
    amount: Decimal
    currency: str | None = None
    currency_source: str | None = None
    is_zero_fee: bool


class FinancialFeeHistory(BaseModel):
    service_id: int
    days: int
    points: list[FeePoint]


class FinancialProviderOut(BaseModel):
    retailer_id: str
    name: str
    service_count: int = 0


# ----------------------------------------------------------- inflation catalog


class InflationPrice(BaseModel):
    price: Decimal
    price_date: date
    price_age_days: int


class InflationPack(BaseModel):
    qty: float | None = None
    unit: str | None = None


class InflationCategoryRef(BaseModel):
    category_id: int
    name: str | None = None
    slug: str | None = None


class InflationItemOut(BaseModel):
    raw_product_id: int = Field(description="Shared inflation record id; not a product id")
    raw_category: str | None = Field(None, description="Two-digit COICOP division of the source, not the product category")
    retailer: RetailerRef
    product_name: str | None = None
    product_key: str | None = None
    variant_key: str | None = None
    brand: str | None = None
    pack: InflationPack
    coicop_code: str | None = None
    category: InflationCategoryRef | None = Field(None, description="Mapped PriceMatch category; null when not classified")
    classification_status: str | None = Field(None, description="coicop_mapped | missing_coicop | unmapped_coicop")
    integration_status: str | None = Field(None, description="core_linked (has a listing) | raw_only")
    listing_id: int | None = Field(None, description="Core offer id when linked")
    product_id: int | None = Field(None, description="Core product id when linked")
    first_seen: date | None = None
    last_seen: date | None = None
    latest_price: InflationPrice | None = Field(None, description="Latest recorded observation; null when none")


class InflationPricePoint(BaseModel):
    recorded_at: date
    price: Decimal


class InflationHistory(BaseModel):
    raw_product_id: int
    days: int
    points: list[InflationPricePoint]


# ------------------------------------------------------------------- health


class HealthOut(BaseModel):
    status: str
    database: str
    version: str
