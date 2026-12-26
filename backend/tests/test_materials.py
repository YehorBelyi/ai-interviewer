"""Integration tests for knowledge base seeding and catalog API endpoints."""

from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import func, select

from app.core.config import settings
from app.db.seed import CATALOG_CACHE_PREFIX, seed_knowledge_base
from app.db.session import ASYNC_SESSION_LOCAL
from app.main import app
from app.models.category import Category
from app.models.material import Material


async def test_seed_knowledge_base_is_idempotent() -> None:
    """Running seed twice should not duplicate categories or materials."""
    async with ASYNC_SESSION_LOCAL() as session:
        await seed_knowledge_base(session)
        categories_second, materials_second = await seed_knowledge_base(session)
        assert categories_second == 0
        assert materials_second == 0

        slugs = set((await session.scalars(select(Category.slug))).all())
        assert {"python", "sql", "docker"}.issubset(slugs)

        material_count = await session.scalar(select(func.count(Material.id)))
        assert material_count is not None and material_count >= 9


async def test_categories_and_materials_filtering_and_caching() -> None:
    """Verify category counts, filtering behavior, validation, and Redis cache keys."""
    async with ASYNC_SESSION_LOCAL() as session:
        await seed_knowledge_base(session)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat_res = await client.get("/api/categories")
        assert cat_res.status_code == 200
        categories = {item["slug"]: item for item in cat_res.json()}
        for slug in ("python", "sql", "docker"):
            assert slug in categories
            assert categories[slug]["materials_count"] >= 3

        all_res = await client.get("/api/materials")
        assert all_res.status_code == 200
        all_items = all_res.json()
        assert len(all_items) >= 9
        first = all_items[0]
        assert first["summary"]
        assert first["reading_time_minutes"] >= 1
        assert "content_md" not in first

        py_res = await client.get("/api/materials?category=python")
        assert py_res.status_code == 200
        py_items = py_res.json()
        assert py_items
        assert all(item["category_slug"] == "python" for item in py_items)

        senior_res = await client.get("/api/materials?level=senior")
        assert senior_res.status_code == 200
        senior_items = senior_res.json()
        assert senior_items
        assert all(item["level"] == "senior" for item in senior_items)

        combo_res = await client.get("/api/materials?category=docker&level=middle")
        assert combo_res.status_code == 200
        combo_items = combo_res.json()
        assert combo_items
        assert all(
            item["category_slug"] == "docker" and item["level"] == "middle"
            for item in combo_items
        )

        empty_res = await client.get("/api/materials?category=nonexistent")
        assert empty_res.status_code == 200
        assert empty_res.json() == []

        invalid_level_res = await client.get("/api/materials?level=expert")
        assert invalid_level_res.status_code == 422

    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        assert await redis_client.get(f"{CATALOG_CACHE_PREFIX}categories") is not None
        assert (
            await redis_client.get(f"{CATALOG_CACHE_PREFIX}materials:docker:middle")
            is not None
        )
    finally:
        await redis_client.aclose()


async def test_material_detail_and_not_found() -> None:
    """Verify full Markdown detail endpoint, Redis caching, and 404 handling."""
    async with ASYNC_SESSION_LOCAL() as session:
        await seed_knowledge_base(session)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        list_res = await client.get("/api/materials")
        assert list_res.status_code == 200
        material_id = list_res.json()[0]["id"]

        detail_res = await client.get(f"/api/materials/{material_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["id"] == material_id
        assert "##" in detail["content_md"]

        missing_res = await client.get("/api/materials/999999")
        assert missing_res.status_code == 404
        assert missing_res.json()["detail"] == "Матеріал не знайдено"

    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        assert (
            await redis_client.get(f"{CATALOG_CACHE_PREFIX}material:{material_id}")
            is not None
        )
    finally:
        await redis_client.aclose()
