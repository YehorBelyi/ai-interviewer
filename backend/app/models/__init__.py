"""ORM model registry so Alembic discovers all tables."""

from app.models.attempt import AttemptAnswer, TestAttempt
from app.models.category import Category
from app.models.chat import ChatMessage, ChatSession
from app.models.material import Material, MaterialChunk
from app.models.test import Question, Test
from app.models.user import User

__all__ = [
    "AttemptAnswer",
    "Category",
    "ChatMessage",
    "ChatSession",
    "Material",
    "MaterialChunk",
    "Question",
    "Test",
    "TestAttempt",
    "User",
]
