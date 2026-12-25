"""Health-check endpoint verifying PostgreSQL, pgvector, and Redis."""

from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.redis import get_redis
from app.db.session import get_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(
    db: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> dict[str, str]:
    """Return connectivity status for PostgreSQL, pgvector, and Redis."""
    postgres_status = "error"
    pgvector_status = "missing"
    redis_status = "error"

    try:
        result = await db.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
        )
        postgres_status = "ok"
        pgvector_status = "ok" if result.scalar() else "missing"
    except (SQLAlchemyError, OSError):
        postgres_status = "error"
        pgvector_status = "error"

    try:
        if await redis_client.ping():
            redis_status = "ok"
    except (RedisError, OSError):
        redis_status = "error"

    overall = (
        "ok"
        if postgres_status == "ok" and pgvector_status == "ok" and redis_status == "ok"
        else "degraded"
    )
    return {
        "status": overall,
        "postgres": postgres_status,
        "pgvector": pgvector_status,
        "redis": redis_status,
    }
