"""Single-choice testing endpoints with Redis-cached AI mistake explanations."""

from datetime import UTC, datetime
import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import TypeAdapter
from redis.asyncio import Redis
from sqlalchemy import case, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.auth import get_current_user, get_optional_user
from app.core.config import settings
from app.db.redis import cache_get, cache_set, enforce_rate_limit, get_redis
from app.db.seed import CATALOG_CACHE_PREFIX
from app.db.session import get_db
from app.models.attempt import AttemptAnswer, TestAttempt
from app.models.category import Category
from app.models.test import Question, Test
from app.models.user import User
from app.schemas.auth import TargetLevel
from app.schemas.test import (
    AttemptAnswerResponse,
    QuestionPublicResponse,
    StartAttemptRequest,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
    TestAttemptDetailResponse,
    TestAttemptSummaryResponse,
    TestDetailResponse,
    TestSummaryResponse,
)
from app.services.rag import (
    MistakeContext,
    RagService,
    RagUnavailableError,
    get_rag_service,
)

router = APIRouter(prefix="/api", tags=["tests"])

CATALOG_CACHE_TTL = 300
TEST_LIST_ADAPTER = TypeAdapter(list[TestSummaryResponse])


def _to_test_summary(
    test_obj: Test,
    category: Category,
    questions_count: int,
) -> dict[str, object]:
    """Build shared summary fields for test list and detail responses."""
    return {
        "id": test_obj.id,
        "category_id": test_obj.category_id,
        "category_slug": category.slug,
        "category_name": category.name,
        "level": test_obj.level,
        "title": test_obj.title,
        "questions_count": questions_count,
        "is_ai_generated": test_obj.is_ai_generated,
        "created_at": test_obj.created_at,
    }


def _to_answer_response(
    answer: AttemptAnswer,
    question: Question,
) -> AttemptAnswerResponse:
    """Serialize an evaluated answer paired with its question content."""
    return AttemptAnswerResponse(
        id=answer.id,
        attempt_id=answer.attempt_id,
        question_id=answer.question_id,
        order_num=question.order_num,
        question_text=question.question_text,
        options=question.options,
        selected_index=answer.selected_index,
        correct_index=question.correct_index,
        is_correct=answer.is_correct,
        base_explanation=question.base_explanation,
        ai_explanation=answer.ai_explanation,
        answered_at=answer.answered_at,
    )


async def _load_accessible_test(
    db: AsyncSession,
    test_id: int,
    user: User | None,
) -> tuple[Test, Category]:
    """Return a public or user-owned test with its questions, or raise 404."""
    row = (
        await db.execute(
            select(Test, Category)
            .join(Category, Test.category_id == Category.id)
            .options(selectinload(Test.questions))
            .where(Test.id == test_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Тест не знайдено",
        )
    test_obj, category = row
    is_private = test_obj.created_by_user_id is not None
    if is_private and (user is None or test_obj.created_by_user_id != user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Тест не знайдено",
        )
    return test_obj, category


async def _build_attempt_detail(
    db: AsyncSession,
    attempt: TestAttempt,
    test_obj: Test,
    category: Category,
) -> TestAttemptDetailResponse:
    """Load ordered evaluated answers and assemble a full attempt response."""
    answer_rows = (
        await db.execute(
            select(AttemptAnswer, Question)
            .join(Question, AttemptAnswer.question_id == Question.id)
            .where(AttemptAnswer.attempt_id == attempt.id)
            .order_by(Question.order_num, AttemptAnswer.id)
        )
    ).all()
    answers = [
        _to_answer_response(answer, question)
        for answer, question in answer_rows
    ]
    return TestAttemptDetailResponse(
        id=attempt.id,
        test_id=attempt.test_id,
        test_title=test_obj.title,
        category_slug=category.slug,
        category_name=category.name,
        level=test_obj.level,
        score=attempt.score,
        total_questions=attempt.total_questions,
        answered_count=len(answers),
        started_at=attempt.started_at,
        completed_at=attempt.completed_at,
        answers=answers,
    )


async def _resolve_mistake_explanation(
    redis_client: Redis,
    rag_service: RagService,
    user_id: int,
    question: Question,
    ctx: MistakeContext,
) -> tuple[str | None, bool]:
    """Fetch AI mistake explanation from Redis (7-day TTL) or Gemini."""
    cache_key = f"explain:{question.id}:{ctx.selected_index}"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        return cached, True

    await enforce_rate_limit(
        redis_client,
        user_id,
        "explain",
        max_requests=settings.explain_rate_limit_per_minute,
    )

    try:
        explanation = await rag_service.explain_mistake(ctx)
    except RagUnavailableError:
        return None, False

    if not explanation:
        return None, False

    await cache_set(
        redis_client,
        cache_key,
        explanation,
        settings.explain_cache_ttl_seconds,
    )
    return explanation, False


@router.get("/tests", response_model=list[TestSummaryResponse])
async def list_tests(
    category: str | None = Query(default=None, max_length=64),
    level: TargetLevel | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> list[TestSummaryResponse]:
    """Return published single-choice tests filtered by category and level."""
    normalized_category = category.strip().lower() if category else None
    cache_key = (
        f"{CATALOG_CACHE_PREFIX}tests:"
        f"{normalized_category or 'all'}:{level or 'all'}"
    )
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        return TEST_LIST_ADAPTER.validate_json(cached)

    questions_subq = (
        select(func.count(Question.id))
        .where(Question.test_id == Test.id)
        .correlate(Test)
        .scalar_subquery()
    )
    level_order = case(
        {"junior": 1, "middle": 2, "senior": 3},
        value=Test.level,
        else_=4,
    )
    stmt = (
        select(Test, Category, questions_subq)
        .join(Category, Test.category_id == Category.id)
        .where(Test.created_by_user_id.is_(None))
        .order_by(level_order, Category.id, Test.id)
    )
    if normalized_category:
        stmt = stmt.where(Category.slug == normalized_category)
    if level is not None:
        stmt = stmt.where(Test.level == level)

    rows = (await db.execute(stmt)).all()
    result = [
        TestSummaryResponse(**_to_test_summary(test_obj, cat, q_count))
        for test_obj, cat, q_count in rows
    ]
    serialized = json.dumps([item.model_dump(mode="json") for item in result])
    await cache_set(redis_client, cache_key, serialized, CATALOG_CACHE_TTL)
    return result


@router.get("/tests/{test_id}", response_model=TestDetailResponse)
async def get_test(
    test_id: int,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> TestDetailResponse:
    """Return a test with ordered public questions (without correct answers)."""
    test_obj, category = await _load_accessible_test(db, test_id, current_user)
    questions = [
        QuestionPublicResponse(
            id=q.id,
            order_num=q.order_num,
            question_text=q.question_text,
            options=q.options,
        )
        for q in test_obj.questions
    ]
    return TestDetailResponse(
        **_to_test_summary(test_obj, category, len(questions)),
        questions=questions,
    )


@router.post(
    "/tests/{test_id}/attempts",
    response_model=TestAttemptDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_attempt(
    test_id: int,
    payload: StartAttemptRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TestAttemptDetailResponse:
    """Start a new attempt or resume an unfinished attempt for the test."""
    test_obj, category = await _load_accessible_test(db, test_id, current_user)
    if not test_obj.questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="У цьому тесті поки немає питань",
        )

    force_new = bool(payload and payload.force_new)
    if force_new:
        await db.execute(
            delete(TestAttempt).where(
                TestAttempt.user_id == current_user.id,
                TestAttempt.test_id == test_obj.id,
                TestAttempt.completed_at.is_(None),
            )
        )
        await db.flush()
    else:
        existing = await db.scalar(
            select(TestAttempt)
            .where(
                TestAttempt.user_id == current_user.id,
                TestAttempt.test_id == test_obj.id,
                TestAttempt.completed_at.is_(None),
            )
            .order_by(TestAttempt.id.desc())
        )
        if existing is not None:
            return await _build_attempt_detail(db, existing, test_obj, category)

    attempt = TestAttempt(
        user_id=current_user.id,
        test_id=test_obj.id,
        score=0,
        total_questions=len(test_obj.questions),
    )
    db.add(attempt)
    await db.commit()
    await db.refresh(attempt)
    return await _build_attempt_detail(db, attempt, test_obj, category)


@router.get("/attempts", response_model=list[TestAttemptSummaryResponse])
async def list_attempts(
    test_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[TestAttemptSummaryResponse]:
    """List the authenticated student's test attempts newest first."""
    answered_subq = (
        select(func.count(AttemptAnswer.id))
        .where(AttemptAnswer.attempt_id == TestAttempt.id)
        .correlate(TestAttempt)
        .scalar_subquery()
    )
    stmt = (
        select(TestAttempt, Test, Category, answered_subq)
        .join(Test, TestAttempt.test_id == Test.id)
        .join(Category, Test.category_id == Category.id)
        .where(TestAttempt.user_id == current_user.id)
        .order_by(TestAttempt.started_at.desc(), TestAttempt.id.desc())
    )
    if test_id is not None:
        stmt = stmt.where(TestAttempt.test_id == test_id)

    rows = (await db.execute(stmt)).all()
    return [
        TestAttemptSummaryResponse(
            id=attempt.id,
            test_id=attempt.test_id,
            test_title=test_obj.title,
            category_slug=category.slug,
            category_name=category.name,
            level=test_obj.level,
            score=attempt.score,
            total_questions=attempt.total_questions,
            answered_count=answered_count,
            started_at=attempt.started_at,
            completed_at=attempt.completed_at,
        )
        for attempt, test_obj, category, answered_count in rows
    ]


@router.get("/attempts/{attempt_id}", response_model=TestAttemptDetailResponse)
async def get_attempt(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TestAttemptDetailResponse:
    """Return a single owned attempt with all evaluated answers."""
    row = (
        await db.execute(
            select(TestAttempt, Test, Category)
            .join(Test, TestAttempt.test_id == Test.id)
            .join(Category, Test.category_id == Category.id)
            .where(
                TestAttempt.id == attempt_id,
                TestAttempt.user_id == current_user.id,
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Спробу тестування не знайдено",
        )
    attempt, test_obj, category = row
    return await _build_attempt_detail(db, attempt, test_obj, category)


class _ExplainDeps:
    """Bundled Redis and RAG dependencies for answer evaluation."""

    def __init__(
        self,
        redis_client: Redis = Depends(get_redis),
        rag_service: RagService = Depends(get_rag_service),
    ) -> None:
        self.redis = redis_client
        self.rag = rag_service


async def _load_attempt_and_question(
    db: AsyncSession,
    attempt_id: int,
    user_id: int,
    payload: SubmitAnswerRequest,
) -> tuple[TestAttempt, Question, Test, Category]:
    """Validate attempt ownership, open state, question membership, and uniqueness."""
    attempt = await db.scalar(
        select(TestAttempt)
        .where(
            TestAttempt.id == attempt_id,
            TestAttempt.user_id == user_id,
        )
        .with_for_update()
    )
    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Спробу тестування не знайдено",
        )
    if attempt.completed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Цю спробу тестування вже завершено",
        )

    q_row = (
        await db.execute(
            select(Question, Test, Category)
            .join(Test, Question.test_id == Test.id)
            .join(Category, Test.category_id == Category.id)
            .where(
                Question.id == payload.question_id,
                Question.test_id == attempt.test_id,
            )
        )
    ).one_or_none()
    if q_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Питання не знайдено у цьому тесті",
        )
    question, test_obj, category = q_row
    if payload.selected_index >= len(question.options):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Неприпустимий індекс варіанту відповіді",
        )

    duplicate = await db.scalar(
        select(AttemptAnswer.id).where(
            AttemptAnswer.attempt_id == attempt.id,
            AttemptAnswer.question_id == question.id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Відповідь на це питання вже збережено",
        )
    return attempt, question, test_obj, category


@router.post(
    "/attempts/{attempt_id}/answers",
    response_model=SubmitAnswerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_answer(
    attempt_id: int,
    payload: SubmitAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    deps: _ExplainDeps = Depends(),
) -> SubmitAnswerResponse:
    """Evaluate one answer, cache/fetch AI mistake explanation, and persist."""
    attempt, question, test_obj, category = await _load_attempt_and_question(
        db, attempt_id, current_user.id, payload
    )

    is_correct = payload.selected_index == question.correct_index
    ai_explanation: str | None = None
    explanation_cached = False
    if not is_correct:
        ctx = MistakeContext(
            category_name=category.name,
            level=test_obj.level,
            question_text=question.question_text,
            options=question.options,
            selected_index=payload.selected_index,
            correct_index=question.correct_index,
            base_explanation=question.base_explanation,
        )
        ai_explanation, explanation_cached = await _resolve_mistake_explanation(
            deps.redis,
            deps.rag,
            current_user.id,
            question,
            ctx,
        )

    if is_correct:
        attempt.score += 1

    answer = AttemptAnswer(
        attempt_id=attempt.id,
        question_id=question.id,
        selected_index=payload.selected_index,
        is_correct=is_correct,
        ai_explanation=ai_explanation,
    )
    db.add(answer)
    await db.flush()

    answered_count = await db.scalar(
        select(func.count(AttemptAnswer.id)).where(
            AttemptAnswer.attempt_id == attempt.id
        )
    ) or 0
    if answered_count >= attempt.total_questions:
        attempt.completed_at = datetime.now(UTC)

    await db.commit()
    await db.refresh(answer)
    await db.refresh(attempt)

    return SubmitAnswerResponse(
        answer=_to_answer_response(answer, question),
        score=attempt.score,
        total_questions=attempt.total_questions,
        answered_count=answered_count,
        is_completed=attempt.completed_at is not None,
        completed_at=attempt.completed_at,
        explanation_cached=explanation_cached,
    )
