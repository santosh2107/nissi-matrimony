"""What the member's dashboard shows: counts only, each from the list it summarises."""

from pydantic import BaseModel

from app.modules.billing.schemas import EntitlementsRead, SubscriptionRead


class DashboardProfile(BaseModel):
    has_profile: bool
    profile_id: str | None
    status: str | None
    completion: int


class DashboardMatches(BaseModel):
    recommended: int
    new: int


class DashboardInterests(BaseModel):
    received_pending: int
    sent_pending: int


class DashboardMembership(BaseModel):
    entitlements: EntitlementsRead
    current: list[SubscriptionRead]


class DashboardVerification(BaseModel):
    phone_verified: bool
    email_verified: bool
    id_verified: bool
    id_status: str | None


class DashboardRead(BaseModel):
    profile: DashboardProfile
    matches: DashboardMatches
    interests: DashboardInterests
    connections: int
    shortlisted: int
    profile_views: int
    profile_views_days: int
    unread_messages: int
    unread_notifications: int
    membership: DashboardMembership
    verification: DashboardVerification
