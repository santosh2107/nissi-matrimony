"""Membership plans, orders, payments, invoices, refunds and coupons.

Money is kept in the smallest unit of the currency (paise for INR). Payments and
invoices cannot be changed or deleted (a database trigger enforces it, see migration
0010); when an account is erased their link to the member is cleared and the
financial record stays.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now


class Feature(StrEnum):
    """What a plan can give. Each is a yes/no, except `interests_per_day` (0 = no limit)."""

    ADVANCED_SEARCH = "advanced_search"
    INTERESTS_PER_DAY = "interests_per_day"
    VISIBILITY_BOOST = "visibility_boost"
    CHAT = "chat"
    CONTACT_ACCESS = "contact_access"


LIMIT_FEATURES = frozenset({Feature.INTERESTS_PER_DAY})


class PaymentProviderName(StrEnum):
    MOCK = "mock"
    RAZORPAY = "razorpay"


class OrderStatus(StrEnum):
    CREATED = "created"
    PAID = "paid"
    FAILED = "failed"


class SubscriptionStatus(StrEnum):
    # Valid from `starts_at` until `ends_at`; past that it has expired.
    ACTIVE = "active"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class RefundStatus(StrEnum):
    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


class CouponKind(StrEnum):
    PERCENT = "percent"
    AMOUNT = "amount"


class WebhookOutcome(StrEnum):
    PROCESSED = "processed"
    IGNORED = "ignored"
    FAILED = "failed"


def _one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


class SubscriptionPlan(Base):
    """A paid membership tier. The free tier is configuration, not a row."""

    __tablename__ = "subscription_plans"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    features: Mapped[list["PlanFeature"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="PlanFeature.feature"
    )
    prices: Mapped[list["PlanPrice"]] = relationship(
        lazy="selectin", order_by="PlanPrice.duration_months"
    )


class PlanFeature(Base):
    __tablename__ = "plan_features"
    __table_args__ = (
        _one_of("feature", Feature),
        UniqueConstraint("plan_id", "feature"),
        CheckConstraint("value >= 0", name="value_not_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="CASCADE")
    )
    feature: Mapped[str] = mapped_column(String(32))
    # 1 or 0 for yes/no features; the daily number for a limit (0 = no limit).
    value: Mapped[int] = mapped_column(Integer)


class PlanPrice(Base):
    """What one duration of a plan costs. A price is never edited: staff add a new one
    and switch the old one off, so earlier orders keep what they were charged."""

    __tablename__ = "plan_prices"
    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        CheckConstraint("duration_months > 0", name="duration_positive"),
        Index(
            "uq_plan_prices_active_duration",
            "plan_id",
            "duration_months",
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="RESTRICT"), index=True
    )
    duration_months: Mapped[int] = mapped_column(Integer)
    amount_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    plan: Mapped[SubscriptionPlan] = relationship(lazy="joined", viewonly=True)


class Coupon(Base):
    __tablename__ = "coupons"
    __table_args__ = (
        _one_of("kind", CouponKind),
        CheckConstraint("value > 0", name="value_positive"),
        CheckConstraint("kind <> 'percent' OR value <= 100", name="percent_at_most_100"),
        CheckConstraint("redemptions >= 0", name="redemptions_not_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    kind: Mapped[str] = mapped_column(String(8))
    # Percent off, or paise off.
    value: Mapped[int] = mapped_column(Integer)
    # Limits the coupon to one plan; any plan when empty.
    plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="RESTRICT")
    )
    max_redemptions: Mapped[int | None] = mapped_column(Integer)
    redemptions: Mapped[int] = mapped_column(Integer, default=0)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class PaymentOrder(Base):
    """A purchase the server priced. The provider is asked to collect `payable_paise`."""

    __tablename__ = "payment_orders"
    __table_args__ = (
        _one_of("status", OrderStatus),
        _one_of("provider", PaymentProviderName),
        CheckConstraint("discount_paise >= 0", name="discount_not_negative"),
        CheckConstraint("payable_paise = amount_paise - discount_paise", name="payable_adds_up"),
        CheckConstraint("payable_paise > 0", name="payable_positive"),
        UniqueConstraint("provider", "provider_order_id"),
        Index("ix_payment_orders_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="RESTRICT")
    )
    plan_price_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plan_prices.id", ondelete="RESTRICT")
    )
    coupon_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("coupons.id", ondelete="RESTRICT")
    )
    provider: Mapped[str] = mapped_column(String(16))
    provider_order_id: Mapped[str | None] = mapped_column(String(64))
    amount_paise: Mapped[int] = mapped_column(Integer)
    discount_paise: Mapped[int] = mapped_column(Integer, default=0)
    payable_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(String(16), default=OrderStatus.CREATED)
    failure_reason: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    price: Mapped[PlanPrice] = relationship(lazy="joined", viewonly=True)
    coupon: Mapped[Coupon | None] = relationship(lazy="joined", viewonly=True)


class Payment(Base):
    """Money the provider confirmed it collected, once per order. Never changed."""

    __tablename__ = "payments"
    __table_args__ = (
        _one_of("provider", PaymentProviderName),
        UniqueConstraint("provider", "provider_payment_id"),
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        Index("ix_payments_user_captured", "user_id", "captured_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_orders.id", ondelete="RESTRICT"), unique=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    provider: Mapped[str] = mapped_column(String(16))
    provider_payment_id: Mapped[str] = mapped_column(String(64))
    amount_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3))
    method: Mapped[str | None] = mapped_column(String(32))
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    order: Mapped[PaymentOrder] = relationship(lazy="joined", viewonly=True)
    invoice: Mapped["Invoice | None"] = relationship(lazy="selectin", viewonly=True)
    refunds: Mapped[list["Refund"]] = relationship(
        lazy="selectin", viewonly=True, order_by="Refund.created_at"
    )


class UserSubscription(Base):
    """What a member bought, with the plan's features as they were at the time."""

    __tablename__ = "user_subscriptions"
    __table_args__ = (
        _one_of("status", SubscriptionStatus),
        CheckConstraint("ends_at > starts_at", name="ends_after_start"),
        Index("ix_user_subscriptions_user_ends", "user_id", "ends_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="RESTRICT")
    )
    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"), unique=True
    )
    plan_name: Mapped[str] = mapped_column(String(80))
    duration_months: Mapped[int] = mapped_column(Integer)
    features: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(16), default=SubscriptionStatus.ACTIVE)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Invoice(Base):
    """Issued with each payment. Prices include tax; the tax part is shown separately."""

    __tablename__ = "invoices"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(32), unique=True)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"), unique=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    plan_name: Mapped[str] = mapped_column(String(80))
    duration_months: Mapped[int] = mapped_column(Integer)
    amount_paise: Mapped[int] = mapped_column(Integer)
    discount_paise: Mapped[int] = mapped_column(Integer)
    total_paise: Mapped[int] = mapped_column(Integer)
    tax_percent: Mapped[int] = mapped_column(Integer)
    tax_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (
        _one_of("status", RefundStatus),
        CheckConstraint("amount_paise > 0", name="amount_positive"),
        UniqueConstraint("provider_refund_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"), index=True
    )
    amount_paise: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=RefundStatus.PENDING)
    provider_refund_id: Mapped[str | None] = mapped_column(String(64))
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PaymentWebhook(Base):
    """Each provider event once. Only ids and the outcome are kept, never the payload,
    which carries the payer's contact details."""

    __tablename__ = "payment_webhooks"
    __table_args__ = (
        _one_of("provider", PaymentProviderName),
        _one_of("outcome", WebhookOutcome),
        UniqueConstraint("provider", "event_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(16))
    event_id: Mapped[str] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(64))
    provider_order_id: Mapped[str | None] = mapped_column(String(64))
    provider_payment_id: Mapped[str | None] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String(16))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
