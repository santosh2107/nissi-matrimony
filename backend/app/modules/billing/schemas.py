import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.billing.models import CouponKind

PlanCode = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9_-]{2,40}$")
]
CouponCode = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9_-]{3,32}$")
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
ProviderId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class PlanFeatures(BaseModel):
    """A plan's features. Leaving a feature out means the plan does not add it."""

    model_config = ConfigDict(extra="forbid")

    advanced_search: bool = False
    visibility_boost: bool = False
    chat: bool = False
    contact_access: bool = False
    # None: the plan does not raise the free limit; 0: no limit.
    interests_per_day: Annotated[int, Field(ge=0, le=10_000)] | None = None


class EntitlementsRead(BaseModel):
    premium: bool
    advanced_search: bool
    visibility_boost: bool
    chat: bool
    contact_access: bool
    interests_per_day: int


class PlanPriceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    duration_months: int
    amount_paise: int
    currency: str


class PlanRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    features: PlanFeatures
    prices: list[PlanPriceRead]


class PlansRead(BaseModel):
    free: EntitlementsRead
    advanced_search_filters: list[str]
    plans: list[PlanRead]


class SubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    plan_name: str
    duration_months: int
    status: str
    # active, upcoming (bought ahead), expired, cancelled or refunded.
    state: str
    starts_at: datetime
    ends_at: datetime
    ended_at: datetime | None


class MySubscriptionRead(BaseModel):
    entitlements: EntitlementsRead
    current: list[SubscriptionRead]
    history: list[SubscriptionRead]


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_price_id: uuid.UUID
    coupon_code: CouponCode | None = None


class OrderRead(BaseModel):
    id: uuid.UUID
    status: str
    plan_name: str
    duration_months: int
    amount_paise: int
    discount_paise: int
    payable_paise: int
    currency: str
    provider: str
    provider_order_id: str | None
    # The provider's public key for its checkout, when it has one.
    provider_key: str | None
    failure_reason: str | None
    expires_at: datetime
    created_at: datetime


class PaymentVerify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: uuid.UUID
    provider_payment_id: ProviderId
    signature: Annotated[str, StringConstraints(min_length=1, max_length=256)]


class PurchaseResult(BaseModel):
    # paid: the membership is active; pending: waiting for the provider; failed.
    status: Literal["paid", "pending", "failed"]
    order: OrderRead
    subscription: SubscriptionRead | None


class MockCheckout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    succeed: bool = True


class MockCheckoutRead(BaseModel):
    provider_payment_id: str
    signature: str


class RefundRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount_paise: int
    status: str
    reason: str
    created_at: datetime
    processed_at: datetime | None


class PaymentRead(BaseModel):
    id: uuid.UUID
    plan_name: str
    duration_months: int
    amount_paise: int
    currency: str
    provider: str
    method: str | None
    captured_at: datetime
    invoice_number: str | None
    refunded_paise: int
    refunds: list[RefundRead]


class InvoiceRead(BaseModel):
    number: str
    issued_at: datetime
    billed_to: str | None
    profile_code: str | None
    plan_name: str
    duration_months: int
    amount_paise: int
    discount_paise: int
    total_paise: int
    tax_percent: int
    tax_paise: int
    taxable_paise: int
    currency: str
    provider: str
    provider_payment_id: str
    refunded_paise: int


# --- Staff ----------------------------------------------------------------------------------


class PlanWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: PlanCode
    name: Name
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = (
        None
    )
    sort_order: Annotated[int, Field(ge=0, le=1000)] = 0
    features: PlanFeatures


class PlanUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = (
        None
    )
    sort_order: Annotated[int, Field(ge=0, le=1000)] | None = None
    is_active: bool | None = None
    features: PlanFeatures | None = None


class PriceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_months: Annotated[int, Field(ge=1, le=36)]
    amount_paise: Annotated[int, Field(ge=1, le=100_000_000)]


class PriceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool


class AdminPriceRead(PlanPriceRead):
    is_active: bool
    created_at: datetime


class AdminPlanRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    sort_order: int
    is_active: bool
    features: PlanFeatures
    prices: list[AdminPriceRead]
    created_at: datetime
    updated_at: datetime


class AdminPlansRead(BaseModel):
    free: EntitlementsRead
    durations: list[int]
    currency: str
    plans: list[AdminPlanRead]


class CouponWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CouponCode
    kind: CouponKind
    value: Annotated[int, Field(ge=1, le=100_000_000)]
    plan_id: uuid.UUID | None = None
    max_redemptions: Annotated[int, Field(ge=1)] | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None

    @field_validator("value")
    @classmethod
    def _percent(cls, value: int, info) -> int:
        if info.data.get("kind") == CouponKind.PERCENT and value > 100:
            raise ValueError("A percentage cannot be over 100")
        return value


class CouponUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool


class CouponRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    kind: str
    value: int
    plan_id: uuid.UUID | None
    max_redemptions: int | None
    redemptions: int
    valid_from: datetime | None
    valid_until: datetime | None
    is_active: bool
    created_at: datetime


class AdminPaymentRead(PaymentRead):
    user_id: uuid.UUID | None
    profile_code: str | None
    order_id: uuid.UUID
    provider_payment_id: str
    discount_paise: int
    coupon_code: str | None
    subscription_id: uuid.UUID | None
    subscription_status: str | None


class PaymentSummary(BaseModel):
    payments: int
    collected_paise: int
    refunded_paise: int
    net_paise: int
    currency: str


class AdminOrderRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    plan_name: str
    duration_months: int
    payable_paise: int
    currency: str
    provider: str
    status: str
    failure_reason: str | None
    created_at: datetime


class RefundCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Leave out to refund what is left of the payment.
    amount_paise: Annotated[int, Field(ge=1)] | None = None
    reason: Reason
    # Ends the membership now. A full refund always ends it.
    end_subscription: bool = False


class SubscriptionCancel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Reason
