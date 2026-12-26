"""Authenticated AI mentor chat endpoints backed by pgvector RAG and Redis rate limits."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.auth import get_current_user
from app.core.config import settings
from app.db.redis import enforce_rate_limit, get_redis
from app.db.session import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.schemas.chat import (
    ChatMessageResponse,
    ChatSessionDetailResponse,
    ChatSessionResponse,
    ChatTurnResponse,
    CreateChatSessionRequest,
    SendChatMessageRequest,
)
from app.services.rag import (
    RagService,
    RagUnavailableError,
    get_rag_service,
    index_missing_materials,
    retrieve_relevant_chunks,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])
DEFAULT_SESSION_TITLE = "Новий діалог"


async def rate_limit_chat(
    current_user: User = Depends(get_current_user),
    redis_client: Redis = Depends(get_redis),
) -> None:
    """Apply per-user Redis rate limiting on LLM chat turns."""
    await enforce_rate_limit(
        redis_client,
        current_user.id,
        "chat",
        max_requests=settings.chat_rate_limit_per_minute,
    )


async def _get_owned_session(
    db: AsyncSession,
    session_id: int,
    user_id: int,
    load_messages: bool = False,
) -> ChatSession:
    """Fetch a chat session belonging to user_id or raise 404."""
    stmt = select(ChatSession).where(
        ChatSession.id == session_id,
        ChatSession.user_id == user_id,
    )
    if load_messages:
        stmt = stmt.options(selectinload(ChatSession.messages))
    chat_session = await db.scalar(stmt)
    if chat_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Сесію чату не знайдено",
        )
    return chat_session


def _derive_session_title(question: str, max_length: int = 60) -> str:
    """Shorten the first student question into a compact session title."""
    cleaned = " ".join(question.split())
    if len(cleaned) <= max_length:
        return cleaned
    return f"{cleaned[:max_length].rstrip()}…"


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ChatSession]:
    """List the authenticated student's chat sessions newest first."""
    sessions = (
        await db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.created_at.desc(), ChatSession.id.desc())
        )
    ).all()
    return list(sessions)


@router.post(
    "/sessions",
    response_model=ChatSessionDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_chat_session(
    payload: CreateChatSessionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatSessionDetailResponse:
    """Create a new chat session for the authenticated student."""
    title = (payload.title or "").strip() or DEFAULT_SESSION_TITLE
    chat_session = ChatSession(user_id=current_user.id, title=title)
    db.add(chat_session)
    await db.commit()
    await db.refresh(chat_session)
    return ChatSessionDetailResponse(
        id=chat_session.id,
        title=chat_session.title,
        created_at=chat_session.created_at,
        messages=[],
    )


@router.get("/sessions/{session_id}", response_model=ChatSessionDetailResponse)
async def get_chat_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatSession:
    """Return a single chat session with its ordered message history."""
    return await _get_owned_session(db, session_id, current_user.id, load_messages=True)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete an owned chat session and its messages."""
    chat_session = await _get_owned_session(db, session_id, current_user.id)
    await db.delete(chat_session)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/sessions/{session_id}/messages",
    response_model=ChatTurnResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_chat)],
)
async def send_chat_message(
    session_id: int,
    payload: SendChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    rag_service: RagService = Depends(get_rag_service),
) -> ChatTurnResponse:
    """Run RAG lookup against pgvector, generate a reply, and persist both turns."""
    chat_session = await _get_owned_session(
        db, session_id, current_user.id, load_messages=True
    )

    try:
        await index_missing_materials(db, rag_service)
        query_vec = await rag_service.embed_query(payload.content)
        contexts, sources = await retrieve_relevant_chunks(db, query_vec, top_k=4)
        history = [(msg.role, msg.content) for msg in chat_session.messages[-6:]]
        answer_text = await rag_service.generate_answer(
            payload.content,
            history,
            contexts,
            current_user.target_level,
        )
    except RagUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if not chat_session.messages and chat_session.title == DEFAULT_SESSION_TITLE:
        chat_session.title = _derive_session_title(payload.content)

    user_msg = ChatMessage(
        session_id=chat_session.id,
        role="user",
        content=payload.content,
        sources=[],
    )
    assistant_msg = ChatMessage(
        session_id=chat_session.id,
        role="assistant",
        content=answer_text,
        sources=sources,
    )
    db.add_all([user_msg, assistant_msg])
    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(assistant_msg)

    return ChatTurnResponse(
        session_id=chat_session.id,
        session_title=chat_session.title,
        user_message=ChatMessageResponse.model_validate(user_msg),
        assistant_message=ChatMessageResponse.model_validate(assistant_msg),
    )
