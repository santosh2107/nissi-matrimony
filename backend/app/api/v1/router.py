from fastapi import APIRouter

from app.api.v1.endpoints import health
from app.modules.auth.router import router as auth_router
from app.modules.chat import router as chat
from app.modules.connections import router as connections
from app.modules.discovery.router import profile_router as discovery_profile_router
from app.modules.discovery.router import router as discovery_router
from app.modules.discovery.router import saved_router
from app.modules.matchmaking.router import router as matches_router
from app.modules.profiles.router import admin_router as profiles_admin_router
from app.modules.profiles.router import media_router
from app.modules.profiles.router import router as profiles_router
from app.modules.users.router import router as users_router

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
api_router.include_router(connections.reports_router, prefix="/reports", tags=["connections"])
api_router.include_router(chat.conversations_router, prefix="/conversations", tags=["chat"])
api_router.include_router(chat.messages_router, prefix="/messages", tags=["chat"])
api_router.include_router(chat.attachments_router, prefix="/attachments", tags=["chat"])
api_router.include_router(chat.socket_router, tags=["chat"])
api_router.include_router(media_router, prefix="/media", tags=["media"])
api_router.include_router(profiles_admin_router, prefix="/admin/profiles", tags=["admin: profiles"])
