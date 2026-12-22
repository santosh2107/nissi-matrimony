from fastapi import APIRouter

from app.api.v1.endpoints import health
from app.modules.admin import router as admin
from app.modules.auth.router import router as auth_router
from app.modules.billing import router as billing
from app.modules.chat import router as chat
from app.modules.connections import router as connections
from app.modules.content import router as content
from app.modules.dashboard.router import router as dashboard_router
from app.modules.discovery.router import profile_router as discovery_profile_router
from app.modules.discovery.router import router as discovery_router
from app.modules.discovery.router import saved_router
from app.modules.matchmaking.router import router as matches_router
from app.modules.moderation import router as moderation
from app.modules.notifications import router as notifications
from app.modules.platform import router as platform
from app.modules.profiles.router import admin_router as profiles_admin_router
from app.modules.profiles.router import media_router, privacy_router
from app.modules.profiles.router import router as profiles_router
from app.modules.users.router import router as users_router
from app.modules.verification import router as verification

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(users_router, prefix="/users", tags=["users"])
api_router.include_router(profiles_router, prefix="/profiles", tags=["profiles"])
# After the profiles router, so that /profiles/me is matched before /profiles/{id}.
api_router.include_router(discovery_profile_router, prefix="/profiles", tags=["discovery"])
api_router.include_router(discovery_router, prefix="/discovery", tags=["discovery"])
api_router.include_router(saved_router, prefix="/saved-searches", tags=["discovery"])
api_router.include_router(matches_router, prefix="/matches", tags=["matchmaking"])
api_router.include_router(connections.profile_router, prefix="/profiles", tags=["connections"])
api_router.include_router(connections.interests_router, prefix="/interests", tags=["connections"])
api_router.include_router(
    connections.connections_router, prefix="/connections", tags=["connections"]
)
api_router.include_router(connections.shortlist_router, prefix="/shortlist", tags=["connections"])
api_router.include_router(connections.blocks_router, prefix="/blocks", tags=["connections"])
# GET /reports/categories; members file reports through the connections router.
api_router.include_router(moderation.categories_router, prefix="/reports", tags=["moderation"])
api_router.include_router(connections.reports_router, prefix="/reports", tags=["connections"])
api_router.include_router(chat.conversations_router, prefix="/conversations", tags=["chat"])
api_router.include_router(chat.messages_router, prefix="/messages", tags=["chat"])
api_router.include_router(chat.attachments_router, prefix="/attachments", tags=["chat"])
api_router.include_router(chat.socket_router, tags=["chat"])
api_router.include_router(media_router, prefix="/media", tags=["media"])
api_router.include_router(profiles_admin_router, prefix="/admin/profiles", tags=["admin: profiles"])
api_router.include_router(privacy_router, prefix="/privacy", tags=["privacy"])
api_router.include_router(verification.router, prefix="/verification", tags=["verification"])
api_router.include_router(
    verification.admin_router, prefix="/admin/verification", tags=["admin: verification"]
)
api_router.include_router(
    verification.document_router, prefix="/admin/verification", tags=["admin: verification"]
)
api_router.include_router(
    moderation.reports_router, prefix="/admin/reports", tags=["admin: moderation"]
)
api_router.include_router(
    moderation.members_router, prefix="/admin/members", tags=["admin: moderation"]
)
api_router.include_router(
    moderation.deletions_router, prefix="/admin/deletion-requests", tags=["admin: moderation"]
)
api_router.include_router(
    moderation.audit_router, prefix="/admin/audit-logs", tags=["admin: audit"]
)
api_router.include_router(billing.plans_router, prefix="/plans", tags=["billing"])
api_router.include_router(billing.subscriptions_router, prefix="/subscriptions", tags=["billing"])
api_router.include_router(billing.payments_router, prefix="/payments", tags=["billing"])
api_router.include_router(billing.webhooks_router, prefix="/webhooks", tags=["billing"])
api_router.include_router(
    billing.admin_plans_router, prefix="/admin/plans", tags=["admin: billing"]
)
api_router.include_router(
    billing.admin_coupons_router, prefix="/admin/coupons", tags=["admin: billing"]
)
api_router.include_router(
    billing.admin_payments_router, prefix="/admin/payments", tags=["admin: billing"]
)
api_router.include_router(
    billing.admin_subscriptions_router, prefix="/admin/subscriptions", tags=["admin: billing"]
)
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(
    notifications.notifications_router, prefix="/notifications", tags=["notifications"]
)
api_router.include_router(
    notifications.preferences_router, prefix="/notification-preferences", tags=["notifications"]
)
api_router.include_router(notifications.devices_router, prefix="/devices", tags=["notifications"])

# Sprint 11: app content and settings for members, and the admin portal.
api_router.include_router(platform.app_config_router, prefix="/app-config", tags=["content"])
api_router.include_router(content.banners_router, prefix="/banners", tags=["content"])
api_router.include_router(content.pages_router, prefix="/pages", tags=["content"])
api_router.include_router(content.master_router, prefix="/master-data", tags=["content"])
api_router.include_router(admin.dashboard_router, prefix="/admin/dashboard", tags=["admin"])
api_router.include_router(admin.users_router, prefix="/admin/users", tags=["admin"])
api_router.include_router(admin.staff_router, prefix="/admin/staff", tags=["admin"])
api_router.include_router(admin.exports_router, prefix="/admin/exports", tags=["admin"])
api_router.include_router(
    platform.admin_settings_router, prefix="/admin/settings", tags=["admin: settings"]
)
api_router.include_router(
    content.admin_banners_router, prefix="/admin/banners", tags=["admin: content"]
)
api_router.include_router(
    content.admin_pages_router, prefix="/admin/pages", tags=["admin: content"]
)
api_router.include_router(
    content.admin_master_router, prefix="/admin/master-data", tags=["admin: content"]
)
api_router.include_router(
    notifications.admin_campaigns_router, prefix="/admin/campaigns", tags=["admin: notifications"]
)
api_router.include_router(
    notifications.admin_templates_router,
    prefix="/admin/notification-templates",
    tags=["admin: notifications"],
)
