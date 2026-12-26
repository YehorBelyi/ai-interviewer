"""Catalog API endpoints for learning categories and materials with Redis caching."""

import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import TypeAdapter
from redis.asyncio import Redis
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.redis import cache_get, cache_set, get_redis
from app.db.seed import CATALOG_CACHE_PREFIX
from app.db.session import get_db
from app.models.category import Category
from app.models.material import Material
from app.models.test import Test
from app.schemas.auth import TargetLevel
from app.schemas.material import (
    CategoryResponse,
    MaterialDetailResponse,
    MaterialSummaryResponse,
    estimate_reading_minutes,
    extract_markdown_summary,
)

router = APIRouter(prefix="/api", tags=["catalog"])

CATALOG_CACHE_TTL = 300
CATEGORY_LIST_ADAPTER = TypeAdapter(list[CategoryResponse])
MATERIAL_LIST_ADAPTER = TypeAdapter(list[MaterialSummaryResponse])


def _to_material_summary(material: Material, category: Category) -> dict[str, object]:
    """Build shared summary fields for list and detail responses."""
    return {
        "id": material.id,
        "category_id": material.category_id,
        "category_slug": category.slug,
        "category_name": category.name,
        "level": material.level,
        "title": material.title,
        "summary": extract_markdown_summary(material.content_md),
        "reading_time_minutes": estimate_reading_minutes(material.content_md),
        "is_ai_generated": material.is_ai_generated,
        "created_at": material.created_at,
    }


@router.get("/categories", response_model=list[CategoryResponse])
async def list_categories(
    db: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> list[CategoryResponse]:
    """Return all learning categories with their published material and test counts."""
    cache_key = f"{CATALOG_CACHE_PREFIX}categories"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        return CATEGORY_LIST_ADAPTER.validate_json(cached)

    materials_subq = (
        select(func.count(Material.id))
        .where(Material.category_id == Category.id)
        .correlate(Category)
        .scalar_subquery()
    )
    tests_subq = (
        select(func.count(Test.id))
        .where(
            Test.category_id == Category.id,
            Test.created_by_user_id.is_(None),
        )
        .correlate(Category)
        .scalar_subquery()
    )
    rows = (
        await db.execute(
            select(Category, materials_subq, tests_subq).order_by(Category.id)
        )
    ).all()

    result = [
        CategoryResponse(
            id=category.id,
            slug=category.slug,
            name=category.name,
            description=category.description,
            materials_count=materials_count,
            tests_count=tests_count,
        )
        for category, materials_count, tests_count in rows
    ]
    serialized = json.dumps([item.model_dump(mode="json") for item in result])
    await cache_set(redis_client, cache_key, serialized, CATALOG_CACHE_TTL)
    return result


@router.get("/materials", response_model=list[MaterialSummaryResponse])
async def list_materials(
    category: str | None = Query(default=None, max_length=64),
    level: TargetLevel | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> list[MaterialSummaryResponse]:
    """Return learning materials filtered by optional category slug and level."""
    normalized_category = category.strip().lower() if category else None
    cache_key = (
        f"{CATALOG_CACHE_PREFIX}materials:"
        f"{normalized_category or 'all'}:{level or 'all'}"
    )
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        return MATERIAL_LIST_ADAPTER.validate_json(cached)

    level_order = case(
        {"junior": 1, "middle": 2, "senior": 3},
        value=Material.level,
        else_=4,
    )
    stmt = (
        select(Material, Category)
        .join(Category, Material.category_id == Category.id)
        .order_by(level_order, Category.id, Material.id)
    )
    if normalized_category:
        stmt = stmt.where(Category.slug == normalized_category)
    if level is not None:
        stmt = stmt.where(Material.level == level)

    rows = (await db.execute(stmt)).all()
    result = [
        MaterialSummaryResponse(**_to_material_summary(material, cat))
        for material, cat in rows
    ]
    serialized = json.dumps([item.model_dump(mode="json") for item in result])
    await cache_set(redis_client, cache_key, serialized, CATALOG_CACHE_TTL)
    return result


@router.get("/materials/{material_id}", response_model=MaterialDetailResponse)
async def get_material(
    material_id: int,
    db: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> MaterialDetailResponse:
    """Return full Markdown content for a single learning material."""
    cache_key = f"{CATALOG_CACHE_PREFIX}material:{material_id}"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        return MaterialDetailResponse.model_validate_json(cached)

    row = (
        await db.execute(
            select(Material, Category)
            .join(Category, Material.category_id == Category.id)
            .where(Material.id == material_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Матеріал не знайдено",
        )

    material, cat = row
    result = MaterialDetailResponse(
        **_to_material_summary(material, cat),
        content_md=material.content_md,
    )
    await cache_set(redis_client, cache_key, result.model_dump_json(), CATALOG_CACHE_TTL)
    return result
