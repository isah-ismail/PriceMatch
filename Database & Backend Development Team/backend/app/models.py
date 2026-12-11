"""ORM models mirroring the ``pricematch`` schema on the shared inflation database
(``database/handover/pricematch_schema.sql``).

Only the tables the API reads or writes are declared. Prices come from the
database views declared in ``views.py``. Shared ``public`` tables (users,
sources, retailers, raw_prices) are reached through those views only.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# BIGINT identity on PostgreSQL; plain INTEGER on SQLite so autoincrement works in tests.
PK = BigInteger().with_variant(Integer, "sqlite")
JSONType = JSONB().with_variant(JSON(), "sqlite")


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("parent_id IS NULL OR parent_id <> id"),
        UniqueConstraint("parent_id", "name"),
    )

    id: Mapped[int] = mapped_column(PK, Identity(always=True), primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    parent: Mapped[Category | None] = relationship(remote_side=[id], back_populates="children")
    children: Mapped[list[Category]] = relationship(back_populates="parent")
    products: Mapped[list[Product]] = relationship(back_populates="category")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("products_category_idx", "category_id"),
        Index("products_model_idx", "brand", "model"),
    )

    id: Mapped[int] = mapped_column(PK, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    brand: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    variant: Mapped[str | None] = mapped_column(Text)
    barcode: Mapped[str | None] = mapped_column(Text, unique=True)
    category_code: Mapped[str | None] = mapped_column(String(2))
    specifications: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, server_default=text("'{}'"))
    image_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))

    category: Mapped[Category | None] = relationship(back_populates="products")
    listings: Mapped[list[Listing]] = relationship(back_populates="product")


class Listing(Base):
    """One retailer's listing of a product. Prices live in the shared price tables, see ``views.py``."""

    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint("source_id", "listing_key"),
        UniqueConstraint("id", "product_id", name="listings_id_product_unique"),
        CheckConstraint("item_condition IN ('new', 'used', 'display', 'refurbished', 'unknown')"),
        Index("listings_product_idx", "product_id"),
        Index("listings_retailer_product_idx", "source_id", "retailer_product_id"),
    )

    id: Mapped[int] = mapped_column(PK, Identity(always=True), primary_key=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    source_id: Mapped[str] = mapped_column(Text, nullable=False)
    raw_product_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    listing_key: Mapped[str] = mapped_column(Text, nullable=False)
    retailer_product_id: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    product_url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    item_condition: Mapped[str] = mapped_column(Text, nullable=False, default="new", server_default="new")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="TRY", server_default="TRY")
    in_stock: Mapped[bool | None] = mapped_column(Boolean)
    availability_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    first_seen_date: Mapped[date | None] = mapped_column(Date)
    last_seen_date: Mapped[date | None] = mapped_column(Date)

    product: Mapped[Product | None] = relationship(back_populates="listings")
    specs: Mapped[ListingSpec | None] = relationship(back_populates="listing", cascade="all, delete-orphan")


class ListingSpec(Base):
    __tablename__ = "listing_specs"

    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), primary_key=True)
    brand: Mapped[str | None] = mapped_column(Text)
    model_code: Mapped[str | None] = mapped_column(Text)
    family: Mapped[str | None] = mapped_column(Text)
    retailer_category: Mapped[str | None] = mapped_column(Text)
    color: Mapped[str | None] = mapped_column(Text)
    color_group: Mapped[str | None] = mapped_column(Text)
    storage_gb: Mapped[Decimal | None] = mapped_column(Numeric)
    ram_gb: Mapped[Decimal | None] = mapped_column(Numeric)
    screen_size_in: Mapped[Decimal | None] = mapped_column(Numeric)
    capacity: Mapped[str | None] = mapped_column(Text)
    processor: Mapped[str | None] = mapped_column(Text)
    connectivity: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    is_bundle: Mapped[bool | None] = mapped_column(Boolean)
    quality_status: Mapped[str | None] = mapped_column(Text)
    quality_reason: Mapped[str | None] = mapped_column(Text)
    attributes: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, server_default=text("'{}'"))
    source_record: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, server_default=text("'{}'"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    listing: Mapped[Listing] = relationship(back_populates="specs")


class Favorite(Base):
    """``user_id`` references ``public.users.id``; the API never creates users."""

    __tablename__ = "favorites"
    __table_args__ = (Index("favorites_product_idx", "product_id"),)

    user_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    product: Mapped[Product] = relationship()


class PriceAlert(Base):
    __tablename__ = "price_alerts"
    __table_args__ = (
        CheckConstraint("target_price > 0", name="price_alerts_target_price_check"),
        Index("price_alerts_user_idx", "user_id"),
        Index("price_alerts_listing_idx", "listing_id"),
    )

    id: Mapped[int] = mapped_column(PK, Identity(always=True), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    listing_id: Mapped[int | None] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    target_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="TRY", server_default="TRY")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    last_triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    product: Mapped[Product] = relationship()
    events: Mapped[list[AlertEvent]] = relationship(back_populates="alert", cascade="all, delete-orphan")


class AlertEvent(Base):
    __tablename__ = "alert_events"
    __table_args__ = (
        UniqueConstraint("alert_id", "price_date"),
        CheckConstraint("delivery_status IN ('pending', 'sent', 'failed')"),
    )

    id: Mapped[int] = mapped_column(PK, Identity(always=True), primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("price_alerts.id", ondelete="CASCADE"), nullable=False)
    observed_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_date: Mapped[date] = mapped_column(Date, nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    delivery_status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default="pending")
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    alert: Mapped[PriceAlert] = relationship(back_populates="events")
