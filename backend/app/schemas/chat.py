"""Pydantic schemas for AI mentor chat sessions, messages, and RAG sources."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.auth import TargetLevel


class ChatSourceResponse(BaseModel):
    """Deduplicated knowledge-base source cited in an assistant reply."""

    material_id: int
    title: str
    category_slug: str
    category_name: str
    level: TargetLevel
    excerpt: str
    similarity: float


class CreateChatSessionRequest(BaseModel):
    """Optional payload for creating a new chat thread."""

    title: str | None = Field(default=None, max_length=255)


class SendChatMessageRequest(BaseModel):
    """Student question payload sent to the RAG mentor."""

    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank messages."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Повідомлення не може бути порожнім")
        return cleaned


class ChatMessageResponse(BaseModel):
    """Persisted user or assistant chat message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    role: Literal["user", "assistant"]
    content: str
    sources: list[ChatSourceResponse]
    created_at: datetime


class ChatSessionResponse(BaseModel):
    """Summary metadata for a chat session list item."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime


class ChatSessionDetailResponse(ChatSessionResponse):
    """Full chat session with ordered message history."""

    messages: list[ChatMessageResponse]


class ChatTurnResponse(BaseModel):
    """Response returned after completing a question/answer turn."""

    session_id: int
    session_title: str
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
