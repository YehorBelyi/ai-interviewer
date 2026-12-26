"""Async Redis client helper and shared rate-limiting guard."""

from collections.abc import AsyncGenerator

from fastapi import HTTPException, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings


async def get_redis() -> AsyncGenerator[Redis, None]:
    """Yield an async Redis client and close it cleanly after use."""
    client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


async def enforce_rate_limit(
    redis_client: Redis,
    user_id: int,
    endpoint: str,
    max_requests: int = 20,
    window_seconds: int = 60,
) -> None:
    """Enforce a fixed-window per-user rate limit in Redis, degrading silently on outage."""
    key = f"rate:{user_id}:{endpoint}"
    try:
        current = await redis_client.incr(key)
        if current == 1:
            await redis_client.expire(key, window_seconds)
    except (RedisError, OSError):
        return

    if current > max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Перевищено ліміт запитів до ШІ-ментора. Зачекайте хвилину та спробуйте знову.",
        )
