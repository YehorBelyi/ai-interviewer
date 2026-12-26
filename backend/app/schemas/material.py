"""Pydantic schemas and helpers for learning categories and materials."""

from datetime import datetime
import re

from pydantic import BaseModel

from app.schemas.auth import TargetLevel

INLINE_MARKDOWN_RE = re.compile(r"[`*_~]+")
LINK_MARKDOWN_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")


def extract_markdown_summary(content_md: str, max_length: int = 180) -> str:
    """Return a clean plain-text preview from the first paragraph of Markdown."""
    in_code_block = False
    paragraph_lines: list[str] = []

    for raw_line in content_md.splitlines():
        line = raw_line.strip()
        if line.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        if not line:
            if paragraph_lines:
                break
            continue
        if line.startswith(("#", "---", "***", "|")):
            continue
        if line.startswith(">"):
            line = line.lstrip(">").strip()
        if line.startswith(("- ", "* ")):
            line = line[2:].strip()
        paragraph_lines.append(line)

    text = " ".join(paragraph_lines)
    text = LINK_MARKDOWN_RE.sub(r"\1", text)
    text = INLINE_MARKDOWN_RE.sub("", text)
    text = re.sub(r"\s+", " ", text).strip()

    if len(text) <= max_length:
        return text
    truncated = text[:max_length].rsplit(" ", 1)[0].rstrip(".,;:")
    return f"{truncated}…"


def estimate_reading_minutes(content_md: str) -> int:
    """Estimate reading time in minutes at ~180 words per minute."""
    words = len(content_md.split())
    return max(1, round(words / 180))


class CategoryResponse(BaseModel):
    """Public learning category with its material and test counts."""

    id: int
    slug: str
    name: str
    description: str
    materials_count: int
    tests_count: int = 0


class MaterialSummaryResponse(BaseModel):
    """Compact catalog representation of a learning material."""

    id: int
    category_id: int
    category_slug: str
    category_name: str
    level: TargetLevel
    title: str
    summary: str
    reading_time_minutes: int
    is_ai_generated: bool
    created_at: datetime


class MaterialDetailResponse(MaterialSummaryResponse):
    """Full learning material payload including raw Markdown content."""

    content_md: str
