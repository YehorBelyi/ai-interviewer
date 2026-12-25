"""Pydantic schemas for authentication and user responses."""

from datetime import datetime
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TargetLevel = Literal["junior", "middle", "senior"]
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    """Payload for student registration."""

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    target_level: TargetLevel = "junior"

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        """Normalize and validate email format."""
        normalized = value.strip().lower()
        if not EMAIL_PATTERN.match(normalized):
            raise ValueError("Некоректний формат email")
        return normalized

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        """Strip whitespace and ensure full name is not blank."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Ім'я має містити щонайменше 2 символи")
        return cleaned


class LoginRequest(BaseModel):
    """Payload for email/password login."""

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Normalize email for case-insensitive lookup."""
        return value.strip().lower()


class UserResponse(BaseModel):
    """Public user profile returned by auth endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    target_level: str
    preferences: dict[str, Any]
    created_at: datetime
