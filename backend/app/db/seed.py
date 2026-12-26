"""Idempotent seed script for initial categories and Markdown study materials."""

import asyncio

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.seed_data import SEED_CATEGORIES, SEED_MATERIALS
from app.db.session import ASYNC_SESSION_LOCAL, engine
from app.models.category import Category
from app.models.material import Material

CATALOG_CACHE_PREFIX = "catalog:v1:"


async def invalidate_catalog_cache(redis_client: Redis | None = None) -> None:
    """Remove cached catalog entries from Redis; ignore connectivity errors."""
    owns_client = redis_client is None
    client = (
        Redis.from_url(settings.redis_url, decode_responses=True)
        if owns_client
        else redis_client
    )
    try:
        keys = [key async for key in client.scan_iter(match=f"{CATALOG_CACHE_PREFIX}*")]
        if keys:
            await client.delete(*keys)
    except (RedisError, OSError):
        pass
    finally:
        if owns_client:
            await client.aclose()


async def seed_knowledge_base(db: AsyncSession) -> tuple[int, int]:
    """Insert missing default categories and materials without creating duplicates."""
    existing_categories = {
        cat.slug: cat for cat in (await db.scalars(select(Category))).all()
    }
    inserted_categories = 0

    for item in SEED_CATEGORIES:
        if item["slug"] in existing_categories:
            continue
        category = Category(
            slug=item["slug"],
            name=item["name"],
            description=item["description"],
        )
        db.add(category)
        existing_categories[item["slug"]] = category
        inserted_categories += 1

    if inserted_categories:
        await db.flush()

    existing_keys = set(
        (
            await db.execute(
                select(Material.category_id, Material.level, Material.title).where(
                    Material.is_ai_generated.is_(False)
                )
            )
        ).all()
    )

    inserted_materials = 0
    for item in SEED_MATERIALS:
        category = existing_categories[item["category_slug"]]
        key = (category.id, item["level"], item["title"])
        if key in existing_keys:
            continue
        db.add(
            Material(
                category_id=category.id,
                level=item["level"],
                title=item["title"],
                content_md=item["content_md"],
                is_ai_generated=False,
            )
        )
        existing_keys.add(key)
        inserted_materials += 1

    if inserted_categories or inserted_materials:
        await db.commit()
        await invalidate_catalog_cache()

    return inserted_categories, inserted_materials


async def _main() -> None:
    """CLI entrypoint: seed the database and print inserted row counts."""
    try:
        async with ASYNC_SESSION_LOCAL() as session:
            categories_added, materials_added = await seed_knowledge_base(session)
        print(
            f"Seed complete: +{categories_added} categories, +{materials_added} materials."
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
