from redis import Redis
from redis.exceptions import RedisError

from app.core.exceptions import RateLimitException, ServiceUnavailableException


def enforce_rate_limit(redis: Redis, key: str, *, limit: int, window_seconds: int) -> None:
    """Allow `limit` calls per fixed window, then raise until the window ends.

    A window of 0 seconds turns the limit off.

    Fails closed: if Redis is down, protected actions are refused, not unlimited.
    """
    if window_seconds <= 0:
        return
    key = f"rate:{key}"
    try:
        with redis.pipeline(transaction=True) as pipe:
            pipe.set(key, 0, ex=window_seconds, nx=True)
            pipe.incr(key)
            pipe.ttl(key)
            _, count, ttl = pipe.execute()
    except RedisError as exc:
        raise ServiceUnavailableException("Please try again shortly") from exc
    if count > limit:
        raise RateLimitException(retry_after=max(ttl, 1))
