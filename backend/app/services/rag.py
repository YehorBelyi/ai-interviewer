"""RAG indexing, pgvector cosine search, and Gemini mentor service."""

import asyncio
from dataclasses import dataclass
import math
import sys
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError
from langchain_google_genai.embeddings import GoogleGenerativeAIError
from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.seed import seed_knowledge_base
from app.db.session import ASYNC_SESSION_LOCAL, engine
from app.models.category import Category
from app.models.material import Material, MaterialChunk
from app.schemas.material import extract_markdown_summary

PLACEHOLDER_KEY = "your-gemini-api-key-here"
MIN_SIMILARITY = 0.15
SYSTEM_PROMPT = (
    "Ти — практичний AI-ментор платформи AI-Interviewer для підготовки "
    "ІТ-розробників. Відповідай українською мовою у чистому Markdown.\n"
    "Правила:\n"
    "1. Адаптуй глибину пояснення під цільовий рівень студента ({target_level}).\n"
    "2. Насамперед спирайся на наданий контекст із навчальних матеріалів платформи "
    "та зазначай назви релевантних конспектів у відповіді.\n"
    "3. Якщо питання виходить за межі наданого контексту, чесно скажи про це й "
    "надай точну технічну відповідь.\n"
    "4. За потреби додавай короткі й коректні приклади коду."
)


EXPLAIN_SYSTEM_PROMPT = (
    "Ти — практичний AI-ментор платформи AI-Interviewer для підготовки "
    "ІТ-розробників. Поясни помилку студента українською мовою у чистому "
    "Markdown (орієнтовно 100–160 слів).\n"
    "Структура відповіді:\n"
    "1. Чому обраний варіант є помилковим.\n"
    "2. Чому правильний варіант є вірним (адаптуй глибину під рівень {level}).\n"
    "3. Короткий приклад коду або правило для запам'ятовування, якщо це доречно."
)
OPTION_LABELS = ("A", "B", "C", "D")


@dataclass(frozen=True)
class MistakeContext:
    """Structured question and answer context for AI mistake explanation."""

    category_name: str
    level: str
    question_text: str
    options: list[str]
    selected_index: int
    correct_index: int
    base_explanation: str


class RagUnavailableError(RuntimeError):
    """Raised when Gemini API is unconfigured or temporarily unavailable."""


def has_gemini_api_key() -> bool:
    """Return True when a non-placeholder GOOGLE_API_KEY is configured."""
    key = settings.google_api_key.strip()
    return bool(key and key != PLACEHOLDER_KEY)


def normalize_vector(values: list[float]) -> list[float]:
    """L2-normalize an embedding vector for cosine similarity search."""
    norm = math.sqrt(sum(val * val for val in values))
    if norm <= 0.0:
        return list(values)
    return [val / norm for val in values]


def _extract_markdown_blocks(content_md: str) -> list[tuple[str, str]]:
    """Split Markdown into (section_heading, block_text) keeping code fences intact."""
    blocks: list[tuple[str, str]] = []
    current_section = ""
    current_lines: list[str] = []
    in_code_block = False

    def flush_block() -> None:
        text = "\n".join(current_lines).strip()
        if text:
            blocks.append((current_section, text))
        current_lines.clear()

    for raw_line in content_md.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            current_lines.append(raw_line)
            if not in_code_block:
                flush_block()
            continue

        if in_code_block:
            current_lines.append(raw_line)
            continue

        if stripped.startswith(("## ", "### ")):
            flush_block()
            current_section = stripped.lstrip("#").strip()
            continue

        if stripped.startswith("# "):
            flush_block()
            continue

        if not stripped:
            flush_block()
            continue

        current_lines.append(raw_line)

    flush_block()
    return blocks


def _slice_large_block(text: str, max_chars: int) -> list[str]:
    """Split an oversized block cleanly along line or character boundaries."""
    if len(text) <= max_chars:
        return [text]

    slices: list[str] = []
    buffer: list[str] = []
    buffer_len = 0

    for line in text.splitlines():
        if len(line) > max_chars:
            if buffer:
                slices.append("\n".join(buffer))
                buffer = []
                buffer_len = 0
            for start in range(0, len(line), max_chars):
                slices.append(line[start : start + max_chars])
            continue

        added_len = len(line) + (1 if buffer else 0)
        if buffer and buffer_len + added_len > max_chars:
            slices.append("\n".join(buffer))
            buffer = [line]
            buffer_len = len(line)
        else:
            buffer.append(line)
            buffer_len += added_len

    if buffer:
        slices.append("\n".join(buffer))
    return slices


def split_markdown_into_chunks(
    header_prefix: str,
    content_md: str,
    max_chars: int = 900,
) -> list[str]:
    """Chunk Markdown study content with contextual headers and intact code blocks."""
    chunks: list[str] = []
    current_section = ""
    current_parts: list[str] = []

    def format_chunk(section: str, parts: list[str]) -> str:
        prefix = f"{header_prefix} — {section}" if section else header_prefix
        return f"{prefix}\n" + "\n\n".join(parts)

    def flush_chunk() -> None:
        if current_parts:
            chunks.append(format_chunk(current_section, current_parts))
            current_parts.clear()

    for section, block in _extract_markdown_blocks(content_md):
        if section != current_section and current_parts:
            flush_chunk()
        current_section = section

        prefix_len = len(f"{header_prefix} — {section}\n") if section else len(header_prefix) + 1
        available = max(200, max_chars - prefix_len)

        for piece in _slice_large_block(block, available):
            candidate = format_chunk(current_section, [*current_parts, piece])
            if current_parts and len(candidate) > max_chars:
                flush_chunk()
                current_section = section
            current_parts.append(piece)

    flush_chunk()
    if not chunks and content_md.strip():
        return [f"{header_prefix}\n{content_md.strip()[:max_chars]}"]
    return chunks


def _require_gemini_key() -> None:
    """Fail fast with a clear message when Gemini API key is not configured."""
    if not has_gemini_api_key():
        raise RagUnavailableError(
            "ШІ-ментор недоступний: вкажіть дійсний GOOGLE_API_KEY у файлі .env."
        )


def _format_context_block(contexts: list[dict[str, Any]]) -> str:
    """Serialize retrieved chunks into a readable prompt context section."""
    if not contexts:
        return "Релевантних фрагментів у базі знань не знайдено."
    parts = [
        (
            f"[Джерело {idx}: {ctx['category_name']} ({ctx['level']}) — "
            f"{ctx['title']}]\n{ctx['content']}"
        )
        for idx, ctx in enumerate(contexts, start=1)
    ]
    return "\n\n".join(parts)


class RagService:
    """Thin LangChain wrapper around Gemini embeddings and chat completion."""

    def _build_embeddings(self) -> GoogleGenerativeAIEmbeddings:
        return GoogleGenerativeAIEmbeddings(
            model=settings.gemini_embedding_model,
            google_api_key=settings.google_api_key,
            output_dimensionality=settings.gemini_embedding_dimensions,
        )

    def _build_chat_model(self) -> ChatGoogleGenerativeAI:
        return ChatGoogleGenerativeAI(
            model=settings.gemini_chat_model,
            google_api_key=settings.google_api_key,
            temperature=0.3,
        )

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Generate L2-normalized 768-dim document embeddings via Gemini."""
        if not texts:
            return []
        _require_gemini_key()
        try:
            raw_vectors = await self._build_embeddings().aembed_documents(
                texts,
                task_type="RETRIEVAL_DOCUMENT",
                output_dimensionality=settings.gemini_embedding_dimensions,
            )
        except (GoogleGenerativeAIError, ValueError, OSError) as exc:
            raise RagUnavailableError(
                f"Не вдалося побудувати векторні ембеддинги: {exc}"
            ) from exc
        return [normalize_vector(vec) for vec in raw_vectors]

    async def embed_query(self, query: str) -> list[float]:
        """Generate an L2-normalized 768-dim query embedding via Gemini."""
        _require_gemini_key()
        try:
            raw_vector = await self._build_embeddings().aembed_query(
                query,
                task_type="RETRIEVAL_QUERY",
                output_dimensionality=settings.gemini_embedding_dimensions,
            )
        except (GoogleGenerativeAIError, ValueError, OSError) as exc:
            raise RagUnavailableError(
                f"Не вдалося опрацювати векторний запит: {exc}"
            ) from exc
        return normalize_vector(raw_vector)

    async def generate_answer(
        self,
        question: str,
        history: list[tuple[str, str]],
        contexts: list[dict[str, Any]],
        target_level: str,
    ) -> str:
        """Generate a grounded Markdown answer using recent chat history and RAG."""
        _require_gemini_key()
        messages: list[BaseMessage] = [
            SystemMessage(content=SYSTEM_PROMPT.format(target_level=target_level))
        ]
        for role, content in history[-6:]:
            if role == "user":
                messages.append(HumanMessage(content=content))
            else:
                messages.append(AIMessage(content=content))

        context_block = _format_context_block(contexts)
        messages.append(
            HumanMessage(
                content=(
                    f"Контекст із бази знань:\n{context_block}\n\n"
                    f"Питання студента:\n{question}"
                )
            )
        )

        try:
            response = await self._build_chat_model().ainvoke(messages)
        except (ChatGoogleGenerativeAIError, GoogleGenerativeAIError, ValueError, OSError) as exc:
            raise RagUnavailableError(
                f"Не вдалося отримати відповідь від Gemini: {exc}"
            ) from exc

        text = getattr(response, "text", None) or str(response.content)
        return text.strip()

    async def explain_mistake(self, ctx: MistakeContext) -> str:
        """Generate a concise Ukrainian Markdown explanation for a wrong test answer."""
        _require_gemini_key()
        options_block = "\n".join(
            f"{OPTION_LABELS[idx]}. {option}"
            for idx, option in enumerate(ctx.options)
        )
        selected_label = OPTION_LABELS[ctx.selected_index]
        correct_label = OPTION_LABELS[ctx.correct_index]
        messages: list[BaseMessage] = [
            SystemMessage(content=EXPLAIN_SYSTEM_PROMPT.format(level=ctx.level)),
            HumanMessage(
                content=(
                    f"Категорія: {ctx.category_name} ({ctx.level})\n"
                    f"Питання: {ctx.question_text}\n\n"
                    f"Варіанти:\n{options_block}\n\n"
                    f"Помилковий вибір студента: {selected_label}. "
                    f"{ctx.options[ctx.selected_index]}\n"
                    f"Правильна відповідь: {correct_label}. "
                    f"{ctx.options[ctx.correct_index]}\n"
                    f"Базове пояснення: {ctx.base_explanation}"
                )
            ),
        ]
        try:
            response = await self._build_chat_model().ainvoke(messages)
        except (ChatGoogleGenerativeAIError, GoogleGenerativeAIError, ValueError, OSError) as exc:
            raise RagUnavailableError(
                f"Не вдалося згенерувати пояснення помилки: {exc}"
            ) from exc

        text = getattr(response, "text", None) or str(response.content)
        return text.strip()


def get_rag_service() -> RagService:
    """FastAPI dependency returning the RAG service instance."""
    return RagService()


async def index_material(
    db: AsyncSession,
    material: Material,
    category_name: str,
    rag_service: RagService,
) -> int:
    """Chunk, embed, and replace pgvector rows for a single learning material."""
    header = f"{category_name} ({material.level}): {material.title}"
    chunks = split_markdown_into_chunks(header, material.content_md)
    embeddings = await rag_service.embed_documents(chunks)

    await db.execute(
        delete(MaterialChunk).where(MaterialChunk.material_id == material.id)
    )
    for idx, (chunk_text, vector) in enumerate(zip(chunks, embeddings, strict=True)):
        db.add(
            MaterialChunk(
                material_id=material.id,
                chunk_index=idx,
                content=chunk_text,
                embedding=vector,
            )
        )
    return len(chunks)


async def index_missing_materials(
    db: AsyncSession,
    rag_service: RagService,
    force_reindex: bool = False,
) -> tuple[int, int]:
    """Index materials without chunks (or all materials when force_reindex=True)."""
    stmt = (
        select(Material, Category)
        .join(Category, Material.category_id == Category.id)
        .order_by(Material.id)
    )
    if not force_reindex:
        has_chunks = exists(
            select(MaterialChunk.id).where(MaterialChunk.material_id == Material.id)
        )
        stmt = stmt.where(~has_chunks)

    rows = (await db.execute(stmt)).all()
    if not rows:
        return 0, 0

    total_chunks = 0
    for material, category in rows:
        total_chunks += await index_material(db, material, category.name, rag_service)

    await db.commit()
    return len(rows), total_chunks


async def retrieve_relevant_chunks(
    db: AsyncSession,
    query_embedding: list[float],
    top_k: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Search pgvector HNSW index and return prompt contexts plus unique sources."""
    distance_col = MaterialChunk.embedding.cosine_distance(query_embedding).label("distance")
    rows = (
        await db.execute(
            select(MaterialChunk, Material, Category, distance_col)
            .join(Material, MaterialChunk.material_id == Material.id)
            .join(Category, Material.category_id == Category.id)
            .order_by(distance_col.asc())
            .limit(top_k)
        )
    ).all()

    contexts: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    seen_materials: set[int] = set()

    for chunk, material, category, distance in rows:
        similarity = round(max(0.0, min(1.0, 1.0 - float(distance))), 3)
        if similarity < MIN_SIMILARITY:
            continue
        contexts.append(
            {
                "title": material.title,
                "category_name": category.name,
                "level": material.level,
                "content": chunk.content,
            }
        )
        if material.id not in seen_materials:
            seen_materials.add(material.id)
            sources.append(
                {
                    "material_id": material.id,
                    "title": material.title,
                    "category_slug": category.slug,
                    "category_name": category.name,
                    "level": material.level,
                    "excerpt": extract_markdown_summary(chunk.content, max_length=160),
                    "similarity": similarity,
                }
            )

    return contexts, sources


async def _main() -> None:
    """CLI entrypoint: seed knowledge base and index missing/all materials."""
    force_reindex = "--reindex" in sys.argv
    try:
        async with ASYNC_SESSION_LOCAL() as session:
            await seed_knowledge_base(session)
            if not has_gemini_api_key():
                print(
                    "Skipping indexing: configure a valid GOOGLE_API_KEY in .env first."
                )
                return
            materials_indexed, chunks_indexed = await index_missing_materials(
                session,
                RagService(),
                force_reindex=force_reindex,
            )
            print(
                f"Indexing complete: {materials_indexed} materials, "
                f"{chunks_indexed} chunks."
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
