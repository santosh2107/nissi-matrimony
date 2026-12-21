from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_redis
from app.core.exceptions import ServiceUnavailableException
from app.core.health import check_dependencies
from app.core.responses import success_response
from app.db.session import get_db

router = APIRouter()


@router.get("/health")
async def health_check(
    db: Session = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> dict:
    """The API process is alive. Always 200; dependency status is informational."""
    return success_response(data=await check_dependencies(db, redis_client))


@router.get("/health/ready")
async def readiness_check(
    db: Session = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> dict:
    """The API can serve traffic. 503 unless every dependency is up."""
    dependencies = await check_dependencies(db, redis_client)
    if any(status == "down" for status in dependencies.values()):
        raise ServiceUnavailableException("Service is not ready", details=dependencies)
    return success_response(data=dependencies)
