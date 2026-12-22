"""Buying a membership, and what staff do with plans, coupons and payments.

A purchase: the server prices an order and opens it with the provider; the app pays on
the provider's page; the server then checks the result with the provider (from the
app's `verify` call or the provider's webhook, whichever comes first) and, once,
records the payment, starts the membership and issues the invoice, in one
transaction. A second report of the same payment finds the order already paid and
changes nothing.
"""

import calendar
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import events
from app.core.config import get_settings
from app.core.events import Event, EventName
from app.core.exceptions import (
    ConflictException,
    NotFoundException,
    RateLimitException,
    ValidationException,
)
from app.db.base import utc_now
from app.modules.billing import entitlements, providers
from app.modules.billing.models import (
    LIMIT_FEATURES,
    Coupon,
    CouponKind,
    Feature,
    Invoice,
    OrderStatus,
    Payment,
    PaymentOrder,
    PaymentProviderName,
    PlanFeature,
    PlanPrice,
    Refund,
    RefundStatus,
    SubscriptionPlan,
    SubscriptionStatus,
    UserSubscription,
    WebhookOutcome,
)
from app.modules.billing.providers import InvalidSignature, MockProvider, ProviderPayment
from app.modules.billing.repository import (
    CouponRepository,
    InvoiceRepository,
    OrderRepository,
    PaymentRepository,
    PlanRepository,
    PriceRepository,
    RefundRepository,
    SubscriptionRepository,
    WebhookRepository,
)
from app.modules.billing.schemas import (
    AdminOrderRead,
    AdminPaymentRead,
    AdminPlanRead,
    AdminPlansRead,
    AdminPriceRead,
    CouponWrite,
    EntitlementsRead,
    InvoiceRead,
    MySubscriptionRead,
    OrderCreate,
    OrderRead,
    PaymentRead,
    PaymentSummary,
    PaymentVerify,
    PlanFeatures,
    PlanPriceRead,
    PlanRead,
    PlansRead,
    PlanUpdate,
    PlanWrite,
    PriceCreate,
    PurchaseResult,
    RefundCreate,
    RefundRead,
    SubscriptionRead,
)
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.profiles.repository import ProfileRepository
from app.modules.profiles.service import public_profile_id
from app.modules.users.models import User

logger = logging.getLogger(__name__)

HOUR = timedelta(hours=1)
PAYMENT_EVENTS = {"payment.captured", "payment.failed", "order.paid"}
REFUND_EVENTS = {"refund.processed", "refund.failed"}


def add_months(moment: datetime, months: int) -> datetime:
    """The same time `months` later; the 31st becomes the month's last day."""
    month_index = moment.month - 1 + months
    year, month = moment.year + month_index // 12, month_index % 12 + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def plan_features(plan: SubscriptionPlan) -> PlanFeatures:
    values: dict[str, Any] = {}
    for row in plan.features:
        values[row.feature] = row.value if row.feature in LIMIT_FEATURES else bool(row.value)
    return PlanFeatures(**values)


def feature_rows(features: PlanFeatures) -> list[PlanFeature]:
    rows = []
    for feature in Feature:
        given = getattr(features, feature.value)
        if feature in LIMIT_FEATURES:
            if given is not None:
                rows.append(PlanFeature(feature=feature.value, value=given))
        elif given:
            rows.append(PlanFeature(feature=feature.value, value=1))
    return rows


def entitlements_read(value: entitlements.Entitlements) -> EntitlementsRead:
    return EntitlementsRead(premium=value.premium, **value.as_features())


def subscription_state(subscription: UserSubscription, now: datetime) -> str:
    if subscription.status != SubscriptionStatus.ACTIVE:
        return subscription.status
    if now < subscription.starts_at:
        return "upcoming"
    if now >= subscription.ends_at:
        return "expired"
    return "active"


def subscription_read(subscription: UserSubscription, now: datetime) -> SubscriptionRead:
    return SubscriptionRead(
        id=subscription.id,
        plan_name=subscription.plan_name,
        duration_months=subscription.duration_months,
        status=subscription.status,
        state=subscription_state(subscription, now),
        starts_at=subscription.starts_at,
        ends_at=subscription.ends_at,
        ended_at=subscription.ended_at,
    )


def _refunded(payment: Payment) -> int:
    return sum(
        refund.amount_paise for refund in payment.refunds if refund.status != RefundStatus.FAILED
    )


def payment_read(payment: Payment) -> PaymentRead:
    return PaymentRead(
        id=payment.id,
        plan_name=payment.order.price.plan.name,
        duration_months=payment.order.price.duration_months,
        amount_paise=payment.amount_paise,
        currency=payment.currency,
        provider=payment.provider,
        method=payment.method,
        captured_at=payment.captured_at,
        invoice_number=payment.invoice.number if payment.invoice else None,
        refunded_paise=_refunded(payment),
        refunds=[RefundRead.model_validate(refund) for refund in payment.refunds],
    )


class BillingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.plans = PlanRepository(db)
        self.prices = PriceRepository(db)
        self.coupons = CouponRepository(db)
        self.orders = OrderRepository(db)
        self.payments = PaymentRepository(db)
        self.refunds = RefundRepository(db)
        self.subscriptions = SubscriptionRepository(db)
        self.invoices = InvoiceRepository(db)
        self.webhooks = WebhookRepository(db)
        # (member, payment) recorded in this transaction, announced after it commits.
        self._recorded: list[tuple[uuid.UUID, uuid.UUID]] = []

    # --- What members see ---------------------------------------------------------------

    def catalogue(self) -> PlansRead:
        currency = get_settings().payment_currency
        plans = []
        for plan in self.plans.listed(active_only=True):
            prices = [
                PlanPriceRead.model_validate(price)
                for price in plan.prices
                if price.is_active and price.currency == currency
            ]
            if prices:
                plans.append(
                    PlanRead(
                        id=plan.id,
                        code=plan.code,
                        name=plan.name,
                        description=plan.description,
                        features=plan_features(plan),
                        prices=prices,
                    )
                )
        return PlansRead(
            free=entitlements_read(entitlements.free_tier()),
            advanced_search_filters=get_settings().advanced_search_filters,
            plans=plans,
        )

    def my_subscription(self, user: User) -> MySubscriptionRead:
        now = utc_now()
        current, history = [], []
        for subscription in self.subscriptions.for_user(user.id):
            read = subscription_read(subscription, now)
            (current if read.state in ("active", "upcoming") else history).append(read)
        current.sort(key=lambda item: item.starts_at)
        return MySubscriptionRead(
            entitlements=entitlements_read(entitlements.for_user(self.db, user.id, now)),
            current=current,
            history=history,
        )

    def history(self, user: User) -> list[PaymentRead]:
        return [payment_read(payment) for payment in self.payments.for_user(user.id)]

    def invoice(self, user: User, payment_id: uuid.UUID) -> InvoiceRead:
        payment = self.payments.get(payment_id)
        if payment is None or payment.user_id != user.id or payment.invoice is None:
            raise NotFoundException("Invoice not found")
        return self.invoice_read(payment)

    def invoice_read(self, payment: Payment) -> InvoiceRead:
        invoice = payment.invoice
        profile = (
            ProfileRepository(self.db).get_by_user(payment.user_id) if payment.user_id else None
        )
        return InvoiceRead(
            number=invoice.number,
            issued_at=invoice.issued_at,
            billed_to=profile.full_name if profile else None,
            profile_code=public_profile_id(profile) if profile else None,
            plan_name=invoice.plan_name,
            duration_months=invoice.duration_months,
            amount_paise=invoice.amount_paise,
            discount_paise=invoice.discount_paise,
            total_paise=invoice.total_paise,
            tax_percent=invoice.tax_percent,
            tax_paise=invoice.tax_paise,
            taxable_paise=invoice.total_paise - invoice.tax_paise,
            currency=invoice.currency,
            provider=payment.provider,
            provider_payment_id=payment.provider_payment_id,
            refunded_paise=_refunded(payment),
        )

    # --- Buying -------------------------------------------------------------------------

    def order_read(self, order: PaymentOrder) -> OrderRead:
        key = None
        if order.provider == PaymentProviderName.RAZORPAY:
            key = get_settings().razorpay_key_id or None
        return OrderRead(
            id=order.id,
            status=order.status,
            plan_name=order.price.plan.name,
            duration_months=order.price.duration_months,
            amount_paise=order.amount_paise,
            discount_paise=order.discount_paise,
            payable_paise=order.payable_paise,
            currency=order.currency,
            provider=order.provider,
            provider_order_id=order.provider_order_id,
            provider_key=key,
            failure_reason=order.failure_reason,
            expires_at=order.expires_at,
            created_at=order.created_at,
        )

    def _coupon_discount(self, user: User, code: str, price: PlanPrice, now: datetime):
        coupon = self.coupons.by_code(code)
        usable = (
            coupon is not None
            and coupon.is_active
            and (coupon.valid_from is None or coupon.valid_from <= now)
            and (coupon.valid_until is None or now < coupon.valid_until)
            and (coupon.plan_id is None or coupon.plan_id == price.plan_id)
            and (coupon.max_redemptions is None or coupon.redemptions < coupon.max_redemptions)
        )
        if not usable:
            raise ValidationException("This coupon is not valid for this plan")
        if self.coupons.used_by(coupon.id, user.id):
            raise ValidationException("You have already used this coupon")
        if coupon.kind == CouponKind.PERCENT:
            return coupon, price.amount_paise * coupon.value // 100
        return coupon, min(coupon.value, price.amount_paise)

    def create_order(self, user: User, data: OrderCreate) -> PaymentOrder:
        settings = get_settings()
        provider = providers.current_provider()
        price = self.prices.get(data.plan_price_id)
        if (
            price is None
            or not price.is_active
            or not price.plan.is_active
            or price.currency != settings.payment_currency
        ):
            raise NotFoundException("This plan is not available")
        now = utc_now()
        if self.orders.created_since(user.id, now - HOUR) >= settings.payment_orders_per_hour:
            raise RateLimitException(int(HOUR.total_seconds()))
        coupon, discount = None, 0
        if data.coupon_code:
            coupon, discount = self._coupon_discount(user, data.coupon_code, price, now)
        payable = price.amount_paise - discount
        if payable < settings.payment_min_amount_paise:
            raise ValidationException("This coupon cannot be used on this plan")
        order = PaymentOrder(
            user_id=user.id,
            plan_id=price.plan_id,
            plan_price_id=price.id,
            coupon_id=coupon.id if coupon else None,
            provider=provider.name,
            amount_paise=price.amount_paise,
            discount_paise=discount,
            payable_paise=payable,
            currency=price.currency,
            expires_at=now + timedelta(minutes=settings.payment_order_ttl_minutes),
        )
        self.orders.add(order)
        order.provider_order_id = provider.create_order(str(order.id), payable, price.currency)
        self.db.commit()
        return order

    def own_order(self, user: User, order_id: uuid.UUID) -> PaymentOrder:
        order = self.orders.get(order_id)
        if order is None or order.user_id != user.id or order.provider_order_id is None:
            raise NotFoundException("Order not found")
        return order

    def mock_checkout(self, user: User, order_id: uuid.UUID, succeed: bool) -> tuple[str, str]:
        """Development only: what the provider's payment page would return to the app."""
        order = self.own_order(user, order_id)
        if get_settings().is_deployed or order.provider != PaymentProviderName.MOCK:
            raise NotFoundException("Order not found")
        if order.status == OrderStatus.PAID:
            raise ConflictException("This order is already paid")
        if utc_now() >= order.expires_at:
            raise ValidationException("This order has expired. Start again")
        return MockProvider().checkout(
            order.provider_order_id, order.payable_paise, order.currency, succeed
        )

    def verify(self, user: User, data: PaymentVerify) -> PurchaseResult:
        """The app's report of a checkout. Trusted only after the provider confirms it."""
        order = self.own_order(user, data.order_id)
        provider = providers.provider_named(order.provider)
        provider.check_signature(order.provider_order_id, data.provider_payment_id, data.signature)
        payment = provider.fetch_payment(data.provider_payment_id)
        if payment.provider_order_id != order.provider_order_id:
            raise InvalidSignature()
        status, subscription = self._settle(order.id, payment)
        self.db.commit()
        self._announce_payments()
        return self.purchase_result(order, status, subscription)

    def _announce_payments(self) -> None:
        """After the commit: tell members about the payments this call recorded."""
        for user_id, payment_id in self._recorded:
            events.publish(
                Event(EventName.PAYMENT_RECEIVED, user_id, user_id, {"payment_id": payment_id})
            )
        self._recorded.clear()

    def purchase_result(
        self, order: PaymentOrder, status: str, subscription: UserSubscription | None
    ) -> PurchaseResult:
        self.db.refresh(order)
        return PurchaseResult(
            status=status,
            order=self.order_read(order),
            subscription=subscription_read(subscription, utc_now()) if subscription else None,
        )

    def order_status(self, user: User, order_id: uuid.UUID) -> PurchaseResult:
        order = self.own_order(user, order_id)
        payment = self.payments.for_order(order.id)
        if payment is not None:
            return self.purchase_result(order, "paid", self.subscriptions.for_payment(payment.id))
        status = "failed" if order.status == OrderStatus.FAILED else "pending"
        return self.purchase_result(order, status, None)

    def _settle(
        self, order_id: uuid.UUID, reported: ProviderPayment
    ) -> tuple[str, UserSubscription | None]:
        """Applies what the provider says about a payment for the order. Locks the order,
        so the app's report and the webhook cannot both record it. Does not commit."""
        order = self.orders.lock(order_id)
        existing = self.payments.for_order(order.id)
        if existing is not None:
            if existing.provider_payment_id != reported.provider_payment_id and reported.captured:
                logger.warning(
                    "Order %s was paid twice (payment %s); refund the second payment",
                    order.id,
                    reported.provider_payment_id,
                )
            return "paid", self.subscriptions.for_payment(existing.id)
        if reported.failed:
            order.status = OrderStatus.FAILED
            order.failure_reason = (reported.failure_reason or "declined")[:64]
            return "failed", None
        if not reported.captured:
            return "pending", None
        if reported.amount_paise != order.payable_paise or reported.currency != order.currency:
            logger.warning(
                "Payment %s does not match order %s", reported.provider_payment_id, order.id
            )
            order.status = OrderStatus.FAILED
            order.failure_reason = "amount_mismatch"
            return "failed", None
        return "paid", self._fulfil(order, reported)

    def _fulfil(self, order: PaymentOrder, reported: ProviderPayment) -> UserSubscription | None:
        settings = get_settings()
        now = utc_now()
        payment = Payment(
            order_id=order.id,
            user_id=order.user_id,
            provider=order.provider,
            provider_payment_id=reported.provider_payment_id,
            amount_paise=reported.amount_paise,
            currency=reported.currency,
            method=reported.method[:32] if reported.method else None,
            captured_at=now,
        )
        try:
            with self.db.begin_nested():
                self.payments.add(payment)
        except IntegrityError as error:
            # The same provider payment was already recorded against another order.
            raise ConflictException("This payment was already used") from error
        plan = self.plans.get(order.plan_id)
        months = order.price.duration_months
        total = order.payable_paise
        tax = total - round(total * 100 / (100 + settings.invoice_tax_percent))
        self.db.add(
            Invoice(
                number=self.invoices.next_number(settings.invoice_prefix, now.year),
                payment_id=payment.id,
                user_id=order.user_id,
                plan_name=plan.name,
                duration_months=months,
                amount_paise=order.amount_paise,
                discount_paise=order.discount_paise,
                total_paise=total,
                tax_percent=settings.invoice_tax_percent,
                tax_paise=tax,
                currency=order.currency,
                issued_at=now,
            )
        )
        if order.coupon_id is not None:
            coupon = self.coupons.lock(order.coupon_id)
            coupon.redemptions += 1
        order.status = OrderStatus.PAID
        order.failure_reason = None
        order.paid_at = now
        subscription = None
        if order.user_id is not None:
            # Renewing the same plan continues after the current period; another plan
            # starts now, and the member has the features of both.
            start = max(now, self.subscriptions.latest_end(order.user_id, plan.id, now) or now)
            subscription = UserSubscription(
                user_id=order.user_id,
                plan_id=plan.id,
                payment_id=payment.id,
                plan_name=plan.name,
                duration_months=months,
                features=plan_features(plan).model_dump(exclude_defaults=True),
                starts_at=start,
                ends_at=add_months(start, months),
            )
            self.subscriptions.add(subscription)
            self._recorded.append((order.user_id, payment.id))
        self.db.flush()
        return subscription

    def webhook(self, provider_name: str, body: bytes, headers: dict[str, str]) -> str:
        if provider_name not in set(PaymentProviderName):
            raise NotFoundException("Unknown payment provider")
        provider = providers.provider_named(provider_name)
        event = provider.parse_webhook(body, headers)
        row = self.webhooks.claim(provider.name, event.event_id, event.event_type)
        if row is None:
            return "duplicate"
        outcome = WebhookOutcome.IGNORED
        if event.payment is not None and event.event_type in PAYMENT_EVENTS:
            row.provider_order_id = event.payment.provider_order_id[:64] or None
            row.provider_payment_id = event.payment.provider_payment_id[:64]
            order = self.orders.by_provider_id(provider.name, event.payment.provider_order_id)
            if order is not None:
                try:
                    status, _ = self._settle(order.id, event.payment)
                    outcome = WebhookOutcome.PROCESSED if status != "pending" else outcome
                except ConflictException:
                    outcome = WebhookOutcome.FAILED
        elif event.provider_refund_id and event.event_type in REFUND_EVENTS:
            refund = self.refunds.by_provider_id(event.provider_refund_id)
            if refund is not None and refund.status == RefundStatus.PENDING:
                if event.event_type == "refund.processed":
                    refund.status = RefundStatus.PROCESSED
                    refund.processed_at = utc_now()
                else:
                    refund.status = RefundStatus.FAILED
                outcome = WebhookOutcome.PROCESSED
        row.outcome = outcome
        self.db.commit()
        self._announce_payments()
        return outcome


class BillingAdminService(BillingService):
    """Plans, coupons, payments and refunds, for finance staff. Every change is audited."""

    # --- Plans --------------------------------------------------------------------------

    def admin_plan_read(self, plan: SubscriptionPlan) -> AdminPlanRead:
        return AdminPlanRead(
            id=plan.id,
            code=plan.code,
            name=plan.name,
            description=plan.description,
            sort_order=plan.sort_order,
            is_active=plan.is_active,
            features=plan_features(plan),
            prices=[AdminPriceRead.model_validate(price) for price in plan.prices],
            created_at=plan.created_at,
            updated_at=plan.updated_at,
        )

    def admin_plans(self) -> AdminPlansRead:
        settings = get_settings()
        return AdminPlansRead(
            free=entitlements_read(entitlements.free_tier()),
            durations=settings.plan_durations,
            currency=settings.payment_currency,
            plans=[self.admin_plan_read(plan) for plan in self.plans.listed(active_only=False)],
        )

    def _plan(self, plan_id: uuid.UUID) -> SubscriptionPlan:
        plan = self.plans.get(plan_id)
        if plan is None:
            raise NotFoundException("Plan not found")
        return plan

    def create_plan(self, staff: User, data: PlanWrite) -> SubscriptionPlan:
        if self.plans.by_code(data.code) is not None:
            raise ConflictException("A plan with this code already exists")
        plan = SubscriptionPlan(
            code=data.code,
            name=data.name,
            description=data.description,
            sort_order=data.sort_order,
            is_active=False,
            features=feature_rows(data.features),
        )
        self.plans.add(plan)
        audit.record(
            self.db,
            staff.id,
            AuditAction.PLAN_CREATED,
            "plan",
            plan.id,
            {"code": plan.code, "features": data.features.model_dump(exclude_defaults=True)},
        )
        self.db.commit()
        self.db.refresh(plan)
        return plan

    def update_plan(self, staff: User, plan_id: uuid.UUID, data: PlanUpdate) -> SubscriptionPlan:
        plan = self._plan(plan_id)
        changes = data.model_dump(exclude_unset=True, exclude={"features"})
        for field, value in changes.items():
            setattr(plan, field, value)
        details: dict[str, Any] = {"changed": sorted(changes)}
        if data.features is not None:
            # Members who already bought keep the features they paid for.
            plan.features = feature_rows(data.features)
            details["features"] = data.features.model_dump(exclude_defaults=True)
        self.db.flush()
        audit.record(self.db, staff.id, AuditAction.PLAN_UPDATED, "plan", plan.id, details)
        self.db.commit()
        self.db.refresh(plan)
        return plan

    def add_price(self, staff: User, plan_id: uuid.UUID, data: PriceCreate) -> SubscriptionPlan:
        """A new price for a duration. It replaces the current one, which is switched off."""
        settings = get_settings()
        plan = self._plan(plan_id)
        if data.duration_months not in settings.plan_durations:
            raise ValidationException(
                "Plans can be priced for "
                + ", ".join(str(months) for months in settings.plan_durations)
                + " months"
            )
        current = self.prices.active_for(plan.id, data.duration_months)
        if current is not None:
            current.is_active = False
            self.db.flush()
        price = PlanPrice(
            plan_id=plan.id,
            duration_months=data.duration_months,
            amount_paise=data.amount_paise,
            currency=settings.payment_currency,
        )
        self.prices.add(price)
        audit.record(
            self.db,
            staff.id,
            AuditAction.PLAN_PRICE_ADDED,
            "plan",
            plan.id,
            {
                "price_id": str(price.id),
                "duration_months": price.duration_months,
                "amount_paise": price.amount_paise,
                "replaced_price_id": str(current.id) if current else None,
            },
        )
        self.db.commit()
        self.db.refresh(plan)
        return plan

    def set_price_active(self, staff: User, price_id: uuid.UUID, active: bool) -> SubscriptionPlan:
        price = self.prices.get(price_id)
        if price is None:
            raise NotFoundException("Price not found")
        if active and not price.is_active:
            if self.prices.active_for(price.plan_id, price.duration_months) is not None:
                raise ConflictException("Switch off the current price for this duration first")
        price.is_active = active
        self.db.flush()
        audit.record(
            self.db,
            staff.id,
            AuditAction.PLAN_PRICE_UPDATED,
            "plan",
            price.plan_id,
            {"price_id": str(price.id), "is_active": active},
        )
        self.db.commit()
        plan = self._plan(price.plan_id)
        self.db.refresh(plan)
        return plan

    # --- Coupons ------------------------------------------------------------------------

    def coupon_list(self) -> list[Coupon]:
        return self.coupons.listed()

    def create_coupon(self, staff: User, data: CouponWrite) -> Coupon:
        if data.plan_id is not None:
            self._plan(data.plan_id)
        if data.valid_from and data.valid_until and data.valid_until <= data.valid_from:
            raise ValidationException("The coupon must end after it starts")
        if self.coupons.by_code(data.code) is not None:
            raise ConflictException("A coupon with this code already exists")
        coupon = Coupon(**data.model_dump())
        self.coupons.add(coupon)
        audit.record(
            self.db,
            staff.id,
            AuditAction.COUPON_CREATED,
            "coupon",
            coupon.id,
            {"code": coupon.code, "kind": coupon.kind, "value": coupon.value},
        )
        self.db.commit()
        return coupon

    def set_coupon_active(self, staff: User, coupon_id: uuid.UUID, active: bool) -> Coupon:
        coupon = self.coupons.get(coupon_id)
        if coupon is None:
            raise NotFoundException("Coupon not found")
        coupon.is_active = active
        self.db.flush()
        audit.record(
            self.db,
            staff.id,
            AuditAction.COUPON_UPDATED,
            "coupon",
            coupon.id,
            {"is_active": active},
        )
        self.db.commit()
        return coupon

    # --- Payments and refunds -----------------------------------------------------------

    def admin_payment_read(self, payment: Payment) -> AdminPaymentRead:
        profile = (
            ProfileRepository(self.db).get_by_user(payment.user_id) if payment.user_id else None
        )
        subscription = self.subscriptions.for_payment(payment.id)
        return AdminPaymentRead(
            **payment_read(payment).model_dump(),
            user_id=payment.user_id,
            profile_code=public_profile_id(profile) if profile else None,
            order_id=payment.order_id,
            provider_payment_id=payment.provider_payment_id,
            discount_paise=payment.order.discount_paise,
            coupon_code=payment.order.coupon.code if payment.order.coupon else None,
            subscription_id=subscription.id if subscription else None,
            subscription_status=(
                subscription_state(subscription, utc_now()) if subscription else None
            ),
        )

    def payment_report(
        self, start: datetime | None, end: datetime | None, page: int, page_size: int
    ) -> tuple[list[AdminPaymentRead], int, PaymentSummary]:
        items, total = self.payments.listed(start, end, (page - 1) * page_size, page_size)
        count, collected, refunded = self.payments.totals(start, end)
        summary = PaymentSummary(
            payments=count,
            collected_paise=collected,
            refunded_paise=refunded,
            net_paise=collected - refunded,
            currency=get_settings().payment_currency,
        )
        return [self.admin_payment_read(item) for item in items], total, summary

    def order_report(
        self, status: OrderStatus | None, page: int, page_size: int
    ) -> tuple[list[AdminOrderRead], int]:
        items, total = self.orders.listed(status, (page - 1) * page_size, page_size)
        return [
            AdminOrderRead(
                id=order.id,
                user_id=order.user_id,
                plan_name=order.price.plan.name,
                duration_months=order.price.duration_months,
                payable_paise=order.payable_paise,
                currency=order.currency,
                provider=order.provider,
                status=order.status,
                failure_reason=order.failure_reason,
                created_at=order.created_at,
            )
            for order in items
        ], total

    def any_invoice(self, payment_id: uuid.UUID) -> InvoiceRead:
        payment = self.payments.get(payment_id)
        if payment is None or payment.invoice is None:
            raise NotFoundException("Invoice not found")
        return self.invoice_read(payment)

    def refund(self, staff: User, payment_id: uuid.UUID, data: RefundCreate) -> Payment:
        payment = self.payments.lock(payment_id)
        if payment is None:
            raise NotFoundException("Payment not found")
        left = payment.amount_paise - self.refunds.refunded(payment.id)
        if left <= 0:
            raise ConflictException("This payment has already been refunded in full")
        amount = data.amount_paise or left
        if amount > left:
            raise ValidationException(f"At most {left} paise of this payment can be refunded")
        provider = providers.provider_named(payment.provider)
        refund = Refund(
            payment_id=payment.id,
            amount_paise=amount,
            reason=data.reason,
            requested_by_user_id=staff.id,
        )
        self.refunds.add(refund)
        provider_refund_id, provider_status = provider.refund(
            payment.provider_payment_id, amount, str(refund.id)
        )
        now = utc_now()
        refund.provider_refund_id = provider_refund_id[:64]
        if provider_status == "processed":
            refund.status, refund.processed_at = RefundStatus.PROCESSED, now
        elif provider_status == "failed":
            refund.status = RefundStatus.FAILED
        ended = False
        subscription = self.subscriptions.for_payment(payment.id)
        if (
            subscription is not None
            and subscription.status == SubscriptionStatus.ACTIVE
            and refund.status != RefundStatus.FAILED
            and (amount == left or data.end_subscription)
        ):
            subscription.status = SubscriptionStatus.REFUNDED
            subscription.ended_at = now
            subscription.end_reason = data.reason
            ended = True
        self.db.flush()
        audit.record(
            self.db,
            staff.id,
            AuditAction.PAYMENT_REFUNDED,
            "payment",
            payment.id,
            {
                "refund_id": str(refund.id),
                "amount_paise": amount,
                "status": refund.status,
                "reason": data.reason,
                "ended_subscription": ended,
            },
        )
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def cancel_subscription(
        self, staff: User, subscription_id: uuid.UUID, reason: str
    ) -> UserSubscription:
        """Ends a membership now, without a refund (for example, for misuse)."""
        subscription = self.subscriptions.get(subscription_id)
        if subscription is None:
            raise NotFoundException("Membership not found")
        if subscription.status != SubscriptionStatus.ACTIVE:
            raise ConflictException("This membership has already ended")
        subscription.status = SubscriptionStatus.CANCELLED
        subscription.ended_at = utc_now()
        subscription.end_reason = reason
        self.db.flush()
        audit.record(
            self.db,
            staff.id,
            AuditAction.SUBSCRIPTION_CANCELLED,
            "subscription",
            subscription.id,
            {"user_id": str(subscription.user_id), "reason": reason},
        )
        self.db.commit()
        return subscription
