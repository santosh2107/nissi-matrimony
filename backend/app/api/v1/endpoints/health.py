import logging

from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cache.redis import get_redis
from app.core.responses import success_response
from app.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def health_check(
    db: Session = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> dict:
    database_status = "up"
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - health check must not raise
        logger.exception("Database health check failed")
        database_status = "down"

    cache_status = "up"
    try:
        await redis_client.ping()
    except Exception:  # noqa: BLE001 - health check must not raise
        logger.exception("Redis health check failed")
        cache_status = "down"

    return success_response(
        data={"database": database_status, "cache": cache_status}
    )
