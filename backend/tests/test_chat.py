"""Unit and integration tests for RAG chunking, pgvector search, and /api/chat."""

import math
from typing import Any
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import delete

from app.core.config import settings
from app.db.seed import seed_knowledge_base
from app.db.session import ASYNC_SESSION_LOCAL
from app.main import app
from app.models.material import MaterialChunk
from app.models.user import User
from app.services.rag import (
    get_rag_service,
    index_missing_materials,
    normalize_vector,
    split_markdown_into_chunks,
)

TOPIC_AXES: list[tuple[int, tuple[str, ...]]] = [
    (0, ("python", "asyncio", "event loop", "корутин", "taskgroup", "gil", "cpython")),
    (1, ("sql", "postgresql", "mvcc", "транзакц", "ізоляц", "індекс", "join", "explain")),
    (2, ("docker", "dockerfile", "compose", "multi-stage", "контейнер", "образ")),
    (3, ("asyncio", "event loop", "корутин")),
    (4, ("mvcc", "ізоляц", "транзакц", "deadlock", "for update")),
    (5, ("multi-stage", "compose", "depends_on")),
]


def _fake_embed(text: str) -> list[float]:
    """Build a deterministic 768-dim L2-normalized vector from topic keywords."""
    lowered = text.lower()
    vec = [0.0] * settings.gemini_embedding_dimensions
    for axis, keywords in TOPIC_AXES:
        for kw in keywords:
            if kw in lowered:
                vec[axis] += 2.0
    vec[6] = 0.05
    return normalize_vector(vec)


class FakeRagService:
    """Deterministic RAG service stub so pytest exercises real pgvector and Redis."""

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Return deterministic keyword embeddings for document chunks."""
        return [_fake_embed(text) for text in texts]

    async def embed_query(self, query: str) -> list[float]:
        """Return a deterministic keyword embedding for a student question."""
        return _fake_embed(query)

    async def generate_answer(
        self,
        question: str,
        history: list[tuple[str, str]],
        contexts: list[dict[str, Any]],
        target_level: str,
    ) -> str:
        """Return a predictable Markdown reply referencing the top retrieved source."""
        source_title = contexts[0]["title"] if contexts else "база знань"
        return (
            f"Відповідь ({target_level}, історія: {len(history)}) на «{question}» "
            f"за матеріалом **{source_title}**."
        )


def test_vector_normalization_and_markdown_chunking() -> None:
    """Verify L2 normalization and intact fenced code blocks during chunking."""
    unit = normalize_vector([3.0, 4.0])
    assert math.isclose(math.sqrt(sum(val * val for val in unit)), 1.0, rel_tol=1e-6)
    assert normalize_vector([0.0, 0.0]) == [0.0, 0.0]

    markdown = (
        "# Заголовок\n\n"
        "## Код\n\n"
        "```python\n"
        "def first():\n"
        "    return 1\n\n"
        "def second():\n"
        "    return 2\n"
        "```\n"
    )
    chunks = split_markdown_into_chunks("Python (junior): Тест", markdown, max_chars=900)
    assert len(chunks) == 1
    assert "Python (junior): Тест — Код" in chunks[0]
    assert "def first():" in chunks[0]
    assert "def second():" in chunks[0]


async def test_rag_indexing_search_sessions_and_rate_limit() -> None:
    """Exercise pgvector indexing, HNSW retrieval, session ownership, and Redis limits."""
    fake_rag = FakeRagService()
    email_a = f"chat_a_{uuid4().hex[:8]}@example.com"
    email_b = f"chat_b_{uuid4().hex[:8]}@example.com"
    user_ids: list[int] = []
    app.dependency_overrides[get_rag_service] = lambda: fake_rag

    try:
        async with ASYNC_SESSION_LOCAL() as session:
            await seed_knowledge_base(session)
            materials_count, chunks_count = await index_missing_materials(
                session,
                fake_rag,  # type: ignore[arg-type]
                force_reindex=True,
            )
            assert materials_count >= 9
            assert chunks_count >= 9

            again_materials, again_chunks = await index_missing_materials(
                session,
                fake_rag,  # type: ignore[arg-type]
                force_reindex=False,
            )
            assert (again_materials, again_chunks) == (0, 0)

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client_a:
            unauth = await client_a.get("/api/chat/sessions")
            assert unauth.status_code == 401

            reg_a = await client_a.post(
                "/api/auth/register",
                json={
                    "email": email_a,
                    "password": "Password123!",
                    "full_name": "Студент А",
                    "target_level": "middle",
                },
            )
            assert reg_a.status_code == 201
            user_a_id = reg_a.json()["id"]
            user_ids.append(user_a_id)

            sess_res = await client_a.post("/api/chat/sessions", json={})
            assert sess_res.status_code == 201
            session_id = sess_res.json()["id"]
            assert sess_res.json()["title"] == "Новий діалог"

            py_turn = await client_a.post(
                f"/api/chat/sessions/{session_id}/messages",
                json={"content": "Як працює asyncio та Event Loop у Python?"},
            )
            assert py_turn.status_code == 201
            py_data = py_turn.json()
            assert py_data["session_title"] != "Новий діалог"
            assert py_data["assistant_message"]["sources"]
            assert py_data["assistant_message"]["sources"][0]["category_slug"] == "python"

            sql_turn = await client_a.post(
                f"/api/chat/sessions/{session_id}/messages",
                json={"content": "Поясни MVCC та рівні ізоляції транзакцій у PostgreSQL"},
            )
            assert sql_turn.status_code == 201
            sql_sources = sql_turn.json()["assistant_message"]["sources"]
            assert sql_sources
            assert sql_sources[0]["category_slug"] == "sql"

            detail = await client_a.get(f"/api/chat/sessions/{session_id}")
            assert detail.status_code == 200
            assert len(detail.json()["messages"]) == 4

            redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
            try:
                await redis_client.set(
                    f"rate:{user_a_id}:chat",
                    str(settings.chat_rate_limit_per_minute),
                    ex=60,
                )
            finally:
                await redis_client.aclose()

            limited = await client_a.post(
                f"/api/chat/sessions/{session_id}/messages",
                json={"content": "Ще одне питання понад ліміт"},
            )
            assert limited.status_code == 429

            async with AsyncClient(transport=transport, base_url="http://test") as client_b:
                reg_b = await client_b.post(
                    "/api/auth/register",
                    json={
                        "email": email_b,
                        "password": "Password123!",
                        "full_name": "Студент Б",
                        "target_level": "junior",
                    },
                )
                assert reg_b.status_code == 201
                user_ids.append(reg_b.json()["id"])

                foreign_get = await client_b.get(f"/api/chat/sessions/{session_id}")
                assert foreign_get.status_code == 404
                foreign_del = await client_b.delete(f"/api/chat/sessions/{session_id}")
                assert foreign_del.status_code == 404

            deleted = await client_a.delete(f"/api/chat/sessions/{session_id}")
            assert deleted.status_code == 204
            after_delete = await client_a.get(f"/api/chat/sessions/{session_id}")
            assert after_delete.status_code == 404
    finally:
        app.dependency_overrides.clear()
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            for uid in user_ids:
                await redis_client.delete(f"rate:{uid}:chat")
        finally:
            await redis_client.aclose()
        async with ASYNC_SESSION_LOCAL() as session:
            await session.execute(delete(MaterialChunk))
            await session.execute(delete(User).where(User.email.in_([email_a, email_b])))
            await session.commit()
