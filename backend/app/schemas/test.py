"""Pydantic schemas for single-choice tests, attempts, and AI mistake explanations."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.auth import TargetLevel


class QuestionPublicResponse(BaseModel):
    """Public single-choice question payload without revealing the correct answer."""

    id: int
    order_num: int
    question_text: str
    options: list[str]


class TestSummaryResponse(BaseModel):
    """Compact test card metadata for catalog listings."""

    __test__ = False

    id: int
    category_id: int
    category_slug: str
    category_name: str
    level: TargetLevel
    title: str
    questions_count: int
    is_ai_generated: bool
    created_at: datetime


class TestDetailResponse(TestSummaryResponse):
    """Test metadata paired with ordered public questions."""

    __test__ = False

    questions: list[QuestionPublicResponse]


class StartAttemptRequest(BaseModel):
    """Optional payload when starting or resuming a test attempt."""

    force_new: bool = False


class SubmitAnswerRequest(BaseModel):
    """Student answer submission for a single question."""

    question_id: int
    selected_index: int = Field(ge=0, le=3)


class AttemptAnswerResponse(BaseModel):
    """Evaluated answer with base and optional AI-generated mistake explanation."""

    id: int
    attempt_id: int
    question_id: int
    order_num: int
    question_text: str
    options: list[str]
    selected_index: int
    correct_index: int
    is_correct: bool
    base_explanation: str
    ai_explanation: str | None
    answered_at: datetime


class TestAttemptSummaryResponse(BaseModel):
    """Summary metadata for a student's test attempt."""

    __test__ = False

    id: int
    test_id: int
    test_title: str
    category_slug: str
    category_name: str
    level: TargetLevel
    score: int
    total_questions: int
    answered_count: int
    started_at: datetime
    completed_at: datetime | None


class TestAttemptDetailResponse(TestAttemptSummaryResponse):
    """Full attempt record including ordered evaluated answers."""

    __test__ = False

    answers: list[AttemptAnswerResponse]


class SubmitAnswerResponse(BaseModel):
    """Result returned immediately after evaluating a submitted answer."""

    answer: AttemptAnswerResponse
    score: int
    total_questions: int
    answered_count: int
    is_completed: bool
    completed_at: datetime | None
    explanation_cached: bool
