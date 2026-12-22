import uuid
from datetime import datetime

from sqlalchemy import exists, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from app.db.repository import BaseRepository
from app.modules.billing.models import (
    Coupon,
    OrderStatus,
    Payment,
    PaymentOrder,
    PaymentWebhook,
    PlanPrice,
    Refund,
    RefundStatus,
    SubscriptionPlan,
    SubscriptionStatus,
    UserSubscription,
)


def membership_running(user_id_column, now: datetime):
    """True where the account in `user_id_column` has a paid membership at `now`."""
    return exists().where(
        UserSubscription.user_id == user_id_column,
        UserSubscription.status == SubscriptionStatus.ACTIVE,
        UserSubscription.starts_at <= now,
        UserSubscription.ends_at > now,
    )


class PlanRepository(BaseRepository[SubscriptionPlan]):
    model = SubscriptionPlan

    def listed(self, *, active_only: bool) -> list[SubscriptionPlan]:
        query = select(SubscriptionPlan).order_by(
            SubscriptionPlan.sort_order, SubscriptionPlan.name
        )
        if active_only:
            query = query.where(SubscriptionPlan.is_active)
        return list(self.db.scalars(query))

    def by_code(self, code: str) -> SubscriptionPlan | None:
        return self.db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == code))


class PriceRepository(BaseRepository[PlanPrice]):
    model = PlanPrice

    def active_for(self, plan_id: uuid.UUID, months: int) -> PlanPrice | None:
        return self.db.scalar(
            select(PlanPrice).where(
                PlanPrice.plan_id == plan_id,
                PlanPrice.duration_months == months,
                PlanPrice.is_active,
            )
        )


class CouponRepository(BaseRepository[Coupon]):
    model = Coupon

    def by_code(self, code: str, *, lock: bool = False) -> Coupon | None:
        query = select(Coupon).where(Coupon.code == code)
        if lock:
            query = query.with_for_update()
        return self.db.scalar(query)

    def lock(self, coupon_id: uuid.UUID) -> Coupon | None:
        return self.db.scalar(select(Coupon).where(Coupon.id == coupon_id).with_for_update())

    def listed(self) -> list[Coupon]:
        return list(self.db.scalars(select(Coupon).order_by(Coupon.created_at.desc())))

    def used_by(self, coupon_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        return (
            self.db.scalar(
                select(PaymentOrder.id).where(
                    PaymentOrder.coupon_id == coupon_id,
                    PaymentOrder.user_id == user_id,
                    PaymentOrder.status == OrderStatus.PAID,
                )
            )
            is not None
        )


class OrderRepository(BaseRepository[PaymentOrder]):
    model = PaymentOrder

    def lock(self, order_id: uuid.UUID) -> PaymentOrder | None:
        return self.db.scalar(
            select(PaymentOrder).where(PaymentOrder.id == order_id).with_for_update(of=PaymentOrder)
        )

    def by_provider_id(self, provider: str, provider_order_id: str) -> PaymentOrder | None:
        return self.db.scalar(
            select(PaymentOrder).where(
                PaymentOrder.provider == provider,
                PaymentOrder.provider_order_id == provider_order_id,
            )
        )

    def created_since(self, user_id: uuid.UUID, since: datetime) -> int:
        return self.db.scalar(
            select(func.count())
            .select_from(PaymentOrder)
            .where(PaymentOrder.user_id == user_id, PaymentOrder.created_at >= since)
        )

    def listed(
        self, status: OrderStatus | None, offset: int, limit: int
    ) -> tuple[list[PaymentOrder], int]:
        conditions = [PaymentOrder.status == status] if status else []
        total = self.db.scalar(select(func.count()).select_from(PaymentOrder).where(*conditions))
        items = self.db.scalars(
            select(PaymentOrder)
            .where(*conditions)
            .order_by(PaymentOrder.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(items), total


class PaymentRepository(BaseRepository[Payment]):
    model = Payment

    def lock(self, payment_id: uuid.UUID) -> Payment | None:
        return self.db.scalar(
            select(Payment).where(Payment.id == payment_id).with_for_update(of=Payment)
        )

    def for_order(self, order_id: uuid.UUID) -> Payment | None:
        return self.db.scalar(select(Payment).where(Payment.order_id == order_id))

    def by_provider_id(self, provider: str, provider_payment_id: str) -> Payment | None:
        return self.db.scalar(
            select(Payment).where(
                Payment.provider == provider, Payment.provider_payment_id == provider_payment_id
            )
        )

    def for_user(self, user_id: uuid.UUID) -> list[Payment]:
        return list(
            self.db.scalars(
                select(Payment)
                .where(Payment.user_id == user_id)
                .order_by(Payment.captured_at.desc())
            )
        )

    def _between(self, start: datetime | None, end: datetime | None) -> list:
        conditions = []
        if start is not None:
            conditions.append(Payment.captured_at >= start)
        if end is not None:
            conditions.append(Payment.captured_at < end)
        return conditions

    def listed(
        self, start: datetime | None, end: datetime | None, offset: int, limit: int
    ) -> tuple[list[Payment], int]:
        conditions = self._between(start, end)
        total = self.db.scalar(select(func.count()).select_from(Payment).where(*conditions))
        items = self.db.scalars(
            select(Payment)
            .where(*conditions)
            .order_by(Payment.captured_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(items), total

    def totals(self, start: datetime | None, end: datetime | None) -> tuple[int, int, int]:
        """Number of payments, paise collected, and paise refunded, in the period."""
        conditions = self._between(start, end)
        count, collected = self.db.execute(
            select(func.count(), func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                *conditions
            )
        ).one()
        refunded = self.db.scalar(
            select(func.coalesce(func.sum(Refund.amount_paise), 0))
            .join(Payment, Payment.id == Refund.payment_id)
            .where(*conditions, Refund.status != RefundStatus.FAILED)
        )
        return count, collected, refunded


class RefundRepository(BaseRepository[Refund]):
    model = Refund

    def refunded(self, payment_id: uuid.UUID) -> int:
        """Paise refunded or being refunded."""
        return self.db.scalar(
            select(func.coalesce(func.sum(Refund.amount_paise), 0)).where(
                Refund.payment_id == payment_id, Refund.status != RefundStatus.FAILED
            )
        )

    def by_provider_id(self, provider_refund_id: str) -> Refund | None:
        return self.db.scalar(select(Refund).where(Refund.provider_refund_id == provider_refund_id))


class SubscriptionRepository(BaseRepository[UserSubscription]):
    model = UserSubscription

    def for_user(self, user_id: uuid.UUID) -> list[UserSubscription]:
        return list(
            self.db.scalars(
                select(UserSubscription)
                .where(UserSubscription.user_id == user_id)
                .order_by(UserSubscription.starts_at.desc())
            )
        )

    def latest_end(self, user_id: uuid.UUID, plan_id: uuid.UUID, now: datetime) -> datetime | None:
        """When the member's still-running memberships of this plan end, if any."""
        return self.db.scalar(
            select(func.max(UserSubscription.ends_at)).where(
                UserSubscription.user_id == user_id,
                UserSubscription.plan_id == plan_id,
                UserSubscription.status == SubscriptionStatus.ACTIVE,
                UserSubscription.ends_at > now,
            )
        )

    def memberships_ending(self, now: datetime, until: datetime) -> list[UserSubscription]:
        """For each member whose paid membership ends between now and `until` and is not
        continued by another subscription, the one that ends last."""
        later = aliased(UserSubscription)
        rows = self.db.scalars(
            select(UserSubscription)
            .where(
                UserSubscription.user_id.is_not(None),
                UserSubscription.status == SubscriptionStatus.ACTIVE,
                UserSubscription.ends_at > now,
                UserSubscription.ends_at <= until,
                ~exists().where(
                    later.user_id == UserSubscription.user_id,
                    later.status == SubscriptionStatus.ACTIVE,
                    later.ends_at > until,
                ),
            )
            .order_by(UserSubscription.ends_at)
        )
        return list({row.user_id: row for row in rows}.values())

    def for_payment(self, payment_id: uuid.UUID) -> UserSubscription | None:
        return self.db.scalar(
            select(UserSubscription).where(UserSubscription.payment_id == payment_id)
        )


class InvoiceRepository:
    def __init__(self, db) -> None:
        self.db = db

    def next_number(self, prefix: str, year: int) -> str:
        sequence = self.db.scalar(text("SELECT nextval('invoice_number_seq')"))
        return f"{prefix}-{year}-{sequence:06d}"


class WebhookRepository(BaseRepository[PaymentWebhook]):
    model = PaymentWebhook

    def claim(self, provider: str, event_id: str, event_type: str) -> PaymentWebhook | None:
        """Records the event; None when it was already received."""
        row_id = self.db.scalar(
            insert(PaymentWebhook)
            .values(
                id=uuid.uuid4(),
                provider=provider,
                event_id=event_id,
                event_type=event_type[:64],
                outcome="ignored",
            )
            .on_conflict_do_nothing(index_elements=["provider", "event_id"])
            .returning(PaymentWebhook.id)
        )
        return self.db.get(PaymentWebhook, row_id) if row_id is not None else None
