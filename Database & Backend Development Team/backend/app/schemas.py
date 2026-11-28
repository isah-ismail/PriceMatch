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
    retailer_id: str = Field(description="Shared retailer id, e.g. `beymen`")
    name: str
    website_url: str | None = None
    offer_count: int = 0


class RetailerRef(BaseModel):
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


# ------------------------------------------------------------------- health


class HealthOut(BaseModel):
    status: str
    database: str
    version: str
