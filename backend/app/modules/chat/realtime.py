"""Redis Pub/Sub and presence for chat.

Each member has a channel; every API instance with a live connection for that
member subscribes to it, so events reach the member whichever instance sent
them. Messages are saved in PostgreSQL before they are published, so a lost
event only delays a message until the app catches up after reconnecting.

Presence is a hash per member of connection id to expiry time. A device keeps
its entry alive while connected; a crashed instance's entries simply expire.
"""

import json
import logging
import time
import uuid
from typing import Any

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def channel(user_id: uuid.UUID) -> str:
    return f"chat:user:{user_id}"


def _presence_key(user_id: uuid.UUID) -> str:
    return f"chat:presence:{user_id}"


def publish(redis: Redis, user_id: uuid.UUID, payload: dict[str, Any]) -> bool:
    """Send an event to the member's devices. Returns False if Redis failed."""
    try:
        redis.publish(channel(user_id), json.dumps(payload, default=str))
        return True
    except RedisError:
        logger.warning("Could not publish a chat event")
        return False


def end_sessions(redis: Redis, user_id: uuid.UUID) -> None:
    """Close the member's live chat connections, after their sessions were revoked."""
    publish(redis, user_id, {"type": "session_ended"})


def mark_online(redis: Redis, user_id: uuid.UUID, connection_id: str) -> None:
    ttl = get_settings().chat_presence_ttl_seconds
    key = _presence_key(user_id)
    try:
        with redis.pipeline() as pipe:
            pipe.hset(key, connection_id, int(time.time()) + ttl)
            pipe.expire(key, ttl)
            pipe.execute()
    except RedisError:
        logger.warning("Could not record presence")


def mark_offline(redis: Redis, user_id: uuid.UUID, connection_id: str) -> None:
    try:
        redis.hdel(_presence_key(user_id), connection_id)
    except RedisError:
        logger.warning("Could not clear presence")


def is_online(redis: Redis, user_id: uuid.UUID) -> bool:
    try:
        expiries = redis.hvals(_presence_key(user_id))
    except RedisError:
        return False
    now = time.time()
    return any(int(expiry) > now for expiry in expiries)
