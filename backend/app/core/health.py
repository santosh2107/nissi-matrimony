import logging
from typing import Literal

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

DependencyStatus = Literal["up", "down"]


async def check_dependencies(db: Session, redis_client: Redis) -> dict[str, DependencyStatus]:
    """Probe Postgres and Redis. Never raises: a failed probe is reported as "down"."""
    database_status: DependencyStatus = "up"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Database health check failed")
        database_status = "down"

    cache_status: DependencyStatus = "up"
    try:
        await redis_client.ping()
    except Exception:
        logger.exception("Redis health check failed")
        cache_status = "down"

    return {"database": database_status, "cache": cache_status}
