from fastapi import APIRouter

from app.api.v1.endpoints import health

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])

# Future sprints register their own routers here, e.g.:
# from app.api.v1.endpoints import auth, profiles
# api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
