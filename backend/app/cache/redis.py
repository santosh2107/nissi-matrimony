from functools import lru_cache

import redis as sync_redis
import redis.asyncio as redis

from app.core.config import get_settings


@lru_cache
def get_redis_pool() -> redis.ConnectionPool:
    settings = get_settings()
    return redis.ConnectionPool.from_url(settings.redis_url, decode_responses=True)


async def get_redis() -> redis.Redis:
    return redis.Redis(connection_pool=get_redis_pool())


@lru_cache
def get_sync_redis() -> sync_redis.Redis:
    """Client for synchronous endpoints, which FastAPI runs in worker threads."""
    return sync_redis.Redis.from_url(get_settings().redis_url, decode_responses=True)
