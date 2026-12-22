import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.responses import ApiResponse, success_response
from app.db.base import utc_now
from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser, require_roles
from app.modules.billing.models import OrderStatus
from app.modules.billing.schemas import (
    AdminOrderRead,
    AdminPaymentRead,
    AdminPlanRead,
    AdminPlansRead,
    CouponRead,
    CouponUpdate,
    CouponWrite,
    InvoiceRead,
    MockCheckout,
    MockCheckoutRead,
    MySubscriptionRead,
    OrderCreate,
    OrderRead,
    PaymentRead,
    PaymentVerify,
    PlansRead,
    PlanUpdate,
    PlanWrite,
    PriceCreate,
    PriceUpdate,
    PurchaseResult,
    RefundCreate,
    SubscriptionCancel,
    SubscriptionRead,
)
from app.modules.billing.service import (
    BillingAdminService,
    BillingService,
    subscription_read,
)
from app.modules.users.models import RoleName

Db = Annotated[Session, Depends(get_db)]

FINANCE_ROLES = (RoleName.SUPER_ADMIN, RoleName.FINANCE_STAFF)

_member = [Depends(require_roles(RoleName.MEMBER))]
plans_router = APIRouter(dependencies=_member)
subscriptions_router = APIRouter(dependencies=_member)
payments_router = APIRouter(dependencies=_member)
# Called by the payment provider: trusted only through the signature on the body.
webhooks_router = APIRouter()

_finance = [Depends(require_roles(*FINANCE_ROLES))]
admin_plans_router = APIRouter(dependencies=_finance)
admin_coupons_router = APIRouter(dependencies=_finance)
admin_payments_router = APIRouter(dependencies=_finance)
admin_subscriptions_router = APIRouter(dependencies=_finance)


def _page_meta(page: int, page_size: int, total: int) -> dict:
    return {"page": page, "page_size": page_size, "total": total}


# --- Members ------------------------------------------------------------------------------


@plans_router.get("", response_model=ApiResponse[PlansRead])
def list_plans(db: Db) -> dict:
    """Plans on sale, with their prices, and what the free tier includes."""
    return success_response(BillingService(db).catalogue())


@subscriptions_router.get("/me", response_model=ApiResponse[MySubscriptionRead])
def my_subscription(user: CurrentUser, db: Db) -> dict:
    """What the member may do now, and their memberships."""
    return success_response(BillingService(db).my_subscription(user))


@payments_router.get("/history", response_model=ApiResponse[list[PaymentRead]])
def payment_history(user: CurrentUser, db: Db) -> dict:
    return success_response(BillingService(db).history(user))


@payments_router.get("/{payment_id}/invoice", response_model=ApiResponse[InvoiceRead])
def payment_invoice(payment_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    return success_response(BillingService(db).invoice(user, payment_id))


@payments_router.post("/orders", response_model=ApiResponse[OrderRead], status_code=201)
def create_order(data: OrderCreate, user: CurrentUser, db: Db) -> dict:
    """Prices the purchase on the server and opens it with the payment provider."""
    service = BillingService(db)
    return success_response(service.order_read(service.create_order(user, data)))


@payments_router.get("/orders/{order_id}", response_model=ApiResponse[PurchaseResult])
def order_status(order_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    return success_response(BillingService(db).order_status(user, order_id))


@payments_router.post(
    "/orders/{order_id}/mock-checkout", response_model=ApiResponse[MockCheckoutRead]
)
def mock_checkout(order_id: uuid.UUID, data: MockCheckout, user: CurrentUser, db: Db) -> dict:
    """Development only (PAYMENT_PROVIDER=mock): stands in for the provider's payment page."""
    payment_id, signature = BillingService(db).mock_checkout(user, order_id, data.succeed)
    return success_response(MockCheckoutRead(provider_payment_id=payment_id, signature=signature))


@payments_router.post("/verify", response_model=ApiResponse[PurchaseResult])
def verify_payment(data: PaymentVerify, user: CurrentUser, db: Db) -> dict:
    """The checkout result from the app. The membership starts only once the provider
    confirms the payment."""
    return success_response(BillingService(db).verify(user, data))


@webhooks_router.post("/{provider}", response_model=ApiResponse[dict])
async def payment_webhook(provider: str, request: Request, db: Db) -> dict:
    body = await request.body()
    headers = {key.lower(): value for key, value in request.headers.items()}
    outcome = await run_in_threadpool(BillingService(db).webhook, provider, body, headers)
    return success_response({"outcome": outcome})


# --- Finance staff ------------------------------------------------------------------------


@admin_plans_router.get("", response_model=ApiResponse[AdminPlansRead])
def admin_plans(db: Db) -> dict:
    return success_response(BillingAdminService(db).admin_plans())


@admin_plans_router.post("", response_model=ApiResponse[AdminPlanRead], status_code=201)
def create_plan(data: PlanWrite, staff: CurrentUser, db: Db) -> dict:
    """New plans start switched off, so prices can be added before members see them."""
    service = BillingAdminService(db)
    return success_response(service.admin_plan_read(service.create_plan(staff, data)))


@admin_plans_router.patch("/{plan_id}", response_model=ApiResponse[AdminPlanRead])
def update_plan(plan_id: uuid.UUID, data: PlanUpdate, staff: CurrentUser, db: Db) -> dict:
    service = BillingAdminService(db)
    return success_response(service.admin_plan_read(service.update_plan(staff, plan_id, data)))


@admin_plans_router.post("/{plan_id}/prices", response_model=ApiResponse[AdminPlanRead])
def add_price(plan_id: uuid.UUID, data: PriceCreate, staff: CurrentUser, db: Db) -> dict:
    service = BillingAdminService(db)
    return success_response(service.admin_plan_read(service.add_price(staff, plan_id, data)))


@admin_plans_router.patch("/prices/{price_id}", response_model=ApiResponse[AdminPlanRead])
def update_price(price_id: uuid.UUID, data: PriceUpdate, staff: CurrentUser, db: Db) -> dict:
    service = BillingAdminService(db)
    plan = service.set_price_active(staff, price_id, data.is_active)
    return success_response(service.admin_plan_read(plan))


@admin_coupons_router.get("", response_model=ApiResponse[list[CouponRead]])
def list_coupons(db: Db) -> dict:
    return success_response(BillingAdminService(db).coupon_list())


@admin_coupons_router.post("", response_model=ApiResponse[CouponRead], status_code=201)
def create_coupon(data: CouponWrite, staff: CurrentUser, db: Db) -> dict:
    return success_response(BillingAdminService(db).create_coupon(staff, data))


@admin_coupons_router.patch("/{coupon_id}", response_model=ApiResponse[CouponRead])
def update_coupon(coupon_id: uuid.UUID, data: CouponUpdate, staff: CurrentUser, db: Db) -> dict:
    return success_response(
        BillingAdminService(db).set_coupon_active(staff, coupon_id, data.is_active)
    )


@admin_payments_router.get("", response_model=ApiResponse[list[AdminPaymentRead]])
def payment_report(
    db: Db,
    start: datetime | None = None,
    end: datetime | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    """Payments captured in the period, newest first; `meta.summary` totals the period."""
    items, total, summary = BillingAdminService(db).payment_report(start, end, page, page_size)
    meta = _page_meta(page, page_size, total) | {"summary": summary.model_dump()}
    return success_response(items, meta=meta)


@admin_payments_router.get("/orders", response_model=ApiResponse[list[AdminOrderRead]])
def order_report(
    db: Db,
    status: OrderStatus | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    """Orders, including those still waiting for payment and those that failed."""
    items, total = BillingAdminService(db).order_report(status, page, page_size)
    return success_response(items, meta=_page_meta(page, page_size, total))


@admin_payments_router.get("/{payment_id}/invoice", response_model=ApiResponse[InvoiceRead])
def admin_invoice(payment_id: uuid.UUID, db: Db) -> dict:
    return success_response(BillingAdminService(db).any_invoice(payment_id))


@admin_payments_router.post("/{payment_id}/refunds", response_model=ApiResponse[AdminPaymentRead])
def refund_payment(payment_id: uuid.UUID, data: RefundCreate, staff: CurrentUser, db: Db) -> dict:
    """Refunds part or all of a payment through the provider. A full refund ends the
    membership it paid for."""
    service = BillingAdminService(db)
    return success_response(service.admin_payment_read(service.refund(staff, payment_id, data)))


@admin_subscriptions_router.post(
    "/{subscription_id}/cancel", response_model=ApiResponse[SubscriptionRead]
)
def cancel_subscription(
    subscription_id: uuid.UUID, data: SubscriptionCancel, staff: CurrentUser, db: Db
) -> dict:
    """Ends a membership now, without a refund."""
    subscription = BillingAdminService(db).cancel_subscription(staff, subscription_id, data.reason)
    return success_response(subscription_read(subscription, utc_now()))
