"""Idempotent seed script for initial categories and Markdown study materials."""

import asyncio

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.seed_data import SEED_CATEGORIES, SEED_MATERIALS
from app.db.seed_tests_data import SEED_TESTS
from app.db.session import ASYNC_SESSION_LOCAL, engine
from app.models.category import Category
from app.models.material import Material
from app.models.test import Question, Test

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

    await seed_tests(db)
    return inserted_categories, inserted_materials


async def seed_tests(db: AsyncSession) -> tuple[int, int]:
    """Insert missing default single-choice tests and questions idempotently."""
    categories = {
        cat.slug: cat for cat in (await db.scalars(select(Category))).all()
    }
    existing_keys = set(
        (
            await db.execute(
                select(Test.category_id, Test.level, Test.title).where(
                    Test.is_ai_generated.is_(False)
                )
            )
        ).all()
    )

    inserted_tests = 0
    inserted_questions = 0
    for item in SEED_TESTS:
        category = categories.get(item["category_slug"])
        if category is None:
            continue
        key = (category.id, item["level"], item["title"])
        if key in existing_keys:
            continue
        test_obj = Test(
            category_id=category.id,
            level=item["level"],
            title=item["title"],
            is_ai_generated=False,
        )
        db.add(test_obj)
        await db.flush()
        for order_num, q_data in enumerate(item["questions"], start=1):
            db.add(
                Question(
                    test_id=test_obj.id,
                    order_num=order_num,
                    question_text=q_data["question_text"],
                    options=q_data["options"],
                    correct_index=q_data["correct_index"],
                    base_explanation=q_data["base_explanation"],
                )
            )
            inserted_questions += 1
        existing_keys.add(key)
        inserted_tests += 1

    if inserted_tests or inserted_questions:
        await db.commit()
        await invalidate_catalog_cache()

    return inserted_tests, inserted_questions


async def _main() -> None:
    """CLI entrypoint: seed the database and print inserted row counts."""
    try:
        async with ASYNC_SESSION_LOCAL() as session:
            categories_added, materials_added = await seed_knowledge_base(session)
            tests_added, questions_added = await seed_tests(session)
        print(
            f"Seed complete: +{categories_added} categories, "
            f"+{materials_added} materials, "
            f"+{tests_added} tests, +{questions_added} questions."
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
