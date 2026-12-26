"""FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.materials import router as materials_router
from app.api.tests import router as tests_router
from app.core.config import settings
from app.db.seed import seed_knowledge_base
from app.db.session import ASYNC_SESSION_LOCAL, engine
from app.services.rag import (
    RagService,
    RagUnavailableError,
    has_gemini_api_key,
    index_missing_materials,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage startup seeding, optional RAG indexing, and graceful shutdown."""
    try:
        async with ASYNC_SESSION_LOCAL() as session:
            await seed_knowledge_base(session)
            if has_gemini_api_key():
                await index_missing_materials(session, RagService())
    except (SQLAlchemyError, RagUnavailableError, OSError):
        pass
    yield
    await engine.dispose()


app = FastAPI(
    title="AI-Interviewer API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(materials_router)
app.include_router(tests_router)
app.include_router(chat_router)
