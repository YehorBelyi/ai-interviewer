"""Integration tests for single-choice testing engine and Redis-cached AI explanations."""

from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.db.seed import CATALOG_CACHE_PREFIX, seed_knowledge_base, seed_tests
from app.db.session import ASYNC_SESSION_LOCAL
from app.main import app
from app.models.attempt import AttemptAnswer
from app.models.category import Category
from app.models.test import Question, Test
from app.models.user import User
from app.services.rag import MistakeContext, RagUnavailableError, get_rag_service


class FakeExplainService:
    """Deterministic stub for RagService.explain_mistake tracking call counts."""

    def __init__(self, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    async def explain_mistake(self, ctx: MistakeContext) -> str:
        """Return a predictable Markdown explanation or raise RagUnavailableError."""
        self.calls += 1
        if self.fail:
            raise RagUnavailableError("Gemini недоступний")
        return (
            f"Помилка у питанні ({ctx.category_name}, {ctx.level}): "
            f"варіант {ctx.selected_index} невірний, правильний — {ctx.correct_index}."
        )


def _wrong_index(correct_index: int) -> int:
    """Return a deterministic wrong option index in 0..3."""
    return (correct_index + 1) % 4


async def test_seed_tests_is_idempotent_and_valid() -> None:
    """Verify idempotent seeding of all 9 category x level tests and valid options."""
    async with ASYNC_SESSION_LOCAL() as session:
        await seed_knowledge_base(session)
        tests_second, questions_second = await seed_tests(session)
        assert (tests_second, questions_second) == (0, 0)

        rows = (
            await session.execute(
                select(Test, Category)
                .join(Category, Test.category_id == Category.id)
                .options(selectinload(Test.questions))
                .where(Test.is_ai_generated.is_(False))
            )
        ).all()

        combos = {(cat.slug, test_obj.level) for test_obj, cat in rows}
        expected = {
            (slug, level)
            for slug in ("python", "sql", "docker")
            for level in ("junior", "middle", "senior")
        }
        assert expected.issubset(combos)

        for test_obj, _ in rows:
            assert len(test_obj.questions) >= 5
            for question in test_obj.questions:
                assert len(question.options) == 4
                assert 0 <= question.correct_index <= 3
                assert question.base_explanation.strip()


async def test_tests_catalog_filtering_caching_and_no_answer_leak() -> None:
    """Verify catalog counts, filtering, Redis caching, and hidden correct answers."""
    async with ASYNC_SESSION_LOCAL() as session:
        await seed_knowledge_base(session)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        cat_res = await client.get("/api/categories")
        assert cat_res.status_code == 200
        categories = {item["slug"]: item for item in cat_res.json()}
        for slug in ("python", "sql", "docker"):
            assert categories[slug]["tests_count"] >= 3

        all_res = await client.get("/api/tests")
        assert all_res.status_code == 200
        all_tests = all_res.json()
        assert len(all_tests) >= 9
        assert all_tests[0]["questions_count"] >= 5

        combo_res = await client.get("/api/tests?category=sql&level=senior")
        assert combo_res.status_code == 200
        combo_items = combo_res.json()
        assert combo_items
        assert all(
            item["category_slug"] == "sql" and item["level"] == "senior"
            for item in combo_items
        )

        empty_res = await client.get("/api/tests?category=nonexistent")
        assert empty_res.status_code == 200
        assert empty_res.json() == []

        invalid_res = await client.get("/api/tests?level=expert")
        assert invalid_res.status_code == 422

        test_id = all_tests[0]["id"]
        detail_res = await client.get(f"/api/tests/{test_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert len(detail["questions"]) >= 5
        for question in detail["questions"]:
            assert len(question["options"]) == 4
            assert "correct_index" not in question
            assert "base_explanation" not in question

        missing_res = await client.get("/api/tests/999999")
        assert missing_res.status_code == 404

    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        assert (
            await redis_client.get(f"{CATALOG_CACHE_PREFIX}tests:sql:senior")
            is not None
        )
    finally:
        await redis_client.aclose()


async def test_attempt_lifecycle_mistake_explanation_redis_cache_and_rate_limit() -> None:
    """Exercise attempt resume, answer checks, 7-day cache, ownership, and rate limits."""
    fake_explain = FakeExplainService()
    email_a = f"test_a_{uuid4().hex[:8]}@example.com"
    email_b = f"test_b_{uuid4().hex[:8]}@example.com"
    user_ids: list[int] = []
    redis_keys_to_clean: list[str] = []
    app.dependency_overrides[get_rag_service] = lambda: fake_explain

    try:
        async with ASYNC_SESSION_LOCAL() as session:
            await seed_knowledge_base(session)
            tests = (
                await session.scalars(
                    select(Test)
                    .options(selectinload(Test.questions))
                    .where(Test.is_ai_generated.is_(False))
                    .order_by(Test.id)
                )
            ).all()
            test_obj = tests[0]
            other_question = tests[1].questions[0]
            questions = list(test_obj.questions)

        q1, q2, q3 = questions[0], questions[1], questions[2]
        q2_wrong = _wrong_index(q2.correct_index)
        q3_wrong = _wrong_index(q3.correct_index)
        q2_cache_key = f"explain:{q2.id}:{q2_wrong}"
        q3_cache_key = f"explain:{q3.id}:{q3_wrong}"
        redis_keys_to_clean.extend([q2_cache_key, q3_cache_key])

        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            await redis_client.delete(q2_cache_key, q3_cache_key)
        finally:
            await redis_client.aclose()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client_a:
            unauth = await client_a.post(f"/api/tests/{test_obj.id}/attempts")
            assert unauth.status_code == 401

            reg_a = await client_a.post(
                "/api/auth/register",
                json={
                    "email": email_a,
                    "password": "Password123!",
                    "full_name": "Тестовий Студент А",
                    "target_level": "junior",
                },
            )
            assert reg_a.status_code == 201
            user_ids.append(reg_a.json()["id"])

            start_1 = await client_a.post(f"/api/tests/{test_obj.id}/attempts")
            assert start_1.status_code == 201
            attempt_a_id = start_1.json()["id"]

            resumed = await client_a.post(f"/api/tests/{test_obj.id}/attempts")
            assert resumed.status_code == 201
            assert resumed.json()["id"] == attempt_a_id

            restarted = await client_a.post(
                f"/api/tests/{test_obj.id}/attempts",
                json={"force_new": True},
            )
            assert restarted.status_code == 201
            attempt_a_id = restarted.json()["id"]

            ans_q1 = await client_a.post(
                f"/api/attempts/{attempt_a_id}/answers",
                json={"question_id": q1.id, "selected_index": q1.correct_index},
            )
            assert ans_q1.status_code == 201
            q1_data = ans_q1.json()
            assert q1_data["answer"]["is_correct"] is True
            assert q1_data["answer"]["ai_explanation"] is None
            assert q1_data["score"] == 1
            assert fake_explain.calls == 0

            dup_q1 = await client_a.post(
                f"/api/attempts/{attempt_a_id}/answers",
                json={"question_id": q1.id, "selected_index": q1.correct_index},
            )
            assert dup_q1.status_code == 409

            foreign_q = await client_a.post(
                f"/api/attempts/{attempt_a_id}/answers",
                json={"question_id": other_question.id, "selected_index": 0},
            )
            assert foreign_q.status_code == 404

            ans_q2 = await client_a.post(
                f"/api/attempts/{attempt_a_id}/answers",
                json={"question_id": q2.id, "selected_index": q2_wrong},
            )
            assert ans_q2.status_code == 201
            q2_data = ans_q2.json()
            assert q2_data["answer"]["is_correct"] is False
            assert q2_data["explanation_cached"] is False
            assert q2_data["answer"]["ai_explanation"] is not None
            assert fake_explain.calls == 1

            redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
            try:
                assert await redis_client.get(q2_cache_key) is not None
                assert await redis_client.ttl(q2_cache_key) > 600000
            finally:
                await redis_client.aclose()

            async with ASYNC_SESSION_LOCAL() as session:
                db_ans = await session.scalar(
                    select(AttemptAnswer).where(
                        AttemptAnswer.attempt_id == attempt_a_id,
                        AttemptAnswer.question_id == q2.id,
                    )
                )
                assert db_ans is not None and db_ans.ai_explanation is not None

            async with AsyncClient(transport=transport, base_url="http://test") as client_b:
                reg_b = await client_b.post(
                    "/api/auth/register",
                    json={
                        "email": email_b,
                        "password": "Password123!",
                        "full_name": "Тестовий Студент Б",
                        "target_level": "middle",
                    },
                )
                assert reg_b.status_code == 201
                user_b_id = reg_b.json()["id"]
                user_ids.append(user_b_id)

                forbidden = await client_b.get(f"/api/attempts/{attempt_a_id}")
                assert forbidden.status_code == 404

                start_b = await client_b.post(f"/api/tests/{test_obj.id}/attempts")
                assert start_b.status_code == 201
                attempt_b_id = start_b.json()["id"]

                redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
                try:
                    await redis_client.set(
                        f"rate:{user_b_id}:explain",
                        str(settings.explain_rate_limit_per_minute),
                        ex=60,
                    )
                finally:
                    await redis_client.aclose()

                cached_b = await client_b.post(
                    f"/api/attempts/{attempt_b_id}/answers",
                    json={"question_id": q2.id, "selected_index": q2_wrong},
                )
                assert cached_b.status_code == 201
                assert cached_b.json()["explanation_cached"] is True
                assert fake_explain.calls == 1

                limited_b = await client_b.post(
                    f"/api/attempts/{attempt_b_id}/answers",
                    json={"question_id": q3.id, "selected_index": q3_wrong},
                )
                assert limited_b.status_code == 429

            for remaining in questions[2:]:
                fin = await client_a.post(
                    f"/api/attempts/{attempt_a_id}/answers",
                    json={
                        "question_id": remaining.id,
                        "selected_index": remaining.correct_index,
                    },
                )
                assert fin.status_code == 201
            assert fin.json()["is_completed"] is True
            assert fin.json()["completed_at"] is not None

            detail_a = await client_a.get(f"/api/attempts/{attempt_a_id}")
            assert detail_a.status_code == 200
            assert len(detail_a.json()["answers"]) == len(questions)

            list_a = await client_a.get(f"/api/attempts?test_id={test_obj.id}")
            assert list_a.status_code == 200
            assert any(item["id"] == attempt_a_id for item in list_a.json())

            fresh_attempt = await client_a.post(f"/api/tests/{test_obj.id}/attempts")
            assert fresh_attempt.status_code == 201
            assert fresh_attempt.json()["id"] != attempt_a_id
    finally:
        app.dependency_overrides.clear()
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            keys = [*redis_keys_to_clean, *(f"rate:{uid}:explain" for uid in user_ids)]
            if keys:
                await redis_client.delete(*keys)
        finally:
            await redis_client.aclose()
        async with ASYNC_SESSION_LOCAL() as session:
            await session.execute(delete(User).where(User.email.in_([email_a, email_b])))
            await session.commit()


async def test_mistake_explanation_degrades_gracefully_when_gemini_unavailable() -> None:
    """Verify wrong answers still save with base explanation when Gemini fails."""
    fake_explain = FakeExplainService(fail=True)
    email = f"test_deg_{uuid4().hex[:8]}@example.com"
    cache_key = ""
    user_id: int | None = None
    app.dependency_overrides[get_rag_service] = lambda: fake_explain

    try:
        async with ASYNC_SESSION_LOCAL() as session:
            await seed_knowledge_base(session)
            question = await session.scalar(
                select(Question).order_by(Question.id.desc())
            )
            assert question is not None

        wrong_idx = _wrong_index(question.correct_index)
        cache_key = f"explain:{question.id}:{wrong_idx}"
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            await redis_client.delete(cache_key)
        finally:
            await redis_client.aclose()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            reg = await client.post(
                "/api/auth/register",
                json={
                    "email": email,
                    "password": "Password123!",
                    "full_name": "Тестовий Студент Деградації",
                    "target_level": "senior",
                },
            )
            assert reg.status_code == 201
            user_id = reg.json()["id"]

            start = await client.post(f"/api/tests/{question.test_id}/attempts")
            assert start.status_code == 201
            attempt_id = start.json()["id"]

            res = await client.post(
                f"/api/attempts/{attempt_id}/answers",
                json={"question_id": question.id, "selected_index": wrong_idx},
            )
            assert res.status_code == 201
            data = res.json()
            assert data["answer"]["ai_explanation"] is None
            assert data["answer"]["base_explanation"] == question.base_explanation
            assert data["explanation_cached"] is False

        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            assert await redis_client.get(cache_key) is None
        finally:
            await redis_client.aclose()
    finally:
        app.dependency_overrides.clear()
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            keys = [k for k in (cache_key, f"rate:{user_id}:explain" if user_id else "") if k]
            if keys:
                await redis_client.delete(*keys)
        finally:
            await redis_client.aclose()
        async with ASYNC_SESSION_LOCAL() as session:
            await session.execute(delete(User).where(User.email == email))
            await session.commit()
