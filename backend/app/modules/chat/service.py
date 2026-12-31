"""Saves a person's chat and streams the model's answer into it."""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import aclosing

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionLocal, now
from app.core.errors import AppError, not_found
from app.modules.chat.models import ChatMessage, Conversation
from app.modules.chat.schemas import ConversationOut, MessageOut, without_nul
from app.modules.endpoints import service as endpoints
from app.providers.base import Message

log = logging.getLogger("chat")


async def get_conversation(db: AsyncSession, id_: int, user_id: int) -> Conversation:
    row = await db.scalar(select(Conversation).where(Conversation.id == id_, Conversation.user_id == user_id))
    if row is None:
        raise not_found("Chat")
    return row


async def list_messages(db: AsyncSession, conversation_id: int) -> list[ChatMessage]:
    query = select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.id)
    return list((await db.scalars(query)).all())


def title_from(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= 60 else line[:59].rstrip() + "…"


def event(type_: str, **data) -> str:
    return json.dumps({"type": type_, **data}) + "\n"


async def send(
    db: AsyncSession, user_id: int, conversation_id: int | None, content: str, model_id: int
) -> AsyncIterator[str]:
    """Saves the question, then returns the events of the answer. Problems raised here come before any streaming."""
    conversation = await get_conversation(db, conversation_id, user_id) if conversation_id else None
    target = await endpoints.resolve_model(db, model_id)
    history = []
    if conversation is None:
        conversation = Conversation(user_id=user_id, title=title_from(content))
        db.add(conversation)
        await db.flush()
    else:
        history = [Message(m.role, m.content) for m in await list_messages(db, conversation.id) if m.content]
    conversation.model_id, conversation.updated_at = model_id, now()
    question = ChatMessage(conversation_id=conversation.id, role="user", content=content)
    db.add(question)
    await db.flush()
    # Saved as stopped first, so a crash or a closed page never leaves an answer that looks unfinished forever.
    answer = ChatMessage(conversation_id=conversation.id, role="assistant", model=target.call.model, status="stopped")
    db.add(answer)
    await db.commit()  # Give the connection back before a slow model call.

    start = event(
        "start",
        conversation=ConversationOut.model_validate(conversation).model_dump(mode="json"),
        question=MessageOut.model_validate(question).model_dump(mode="json"),
        answer=MessageOut.model_validate(answer).model_dump(mode="json"),
    )
    messages = endpoints.with_system_prompt(target, [*history, Message("user", content)])
    return stream_answer(target, messages, answer.id, start)


async def stream_answer(
    target: endpoints.Target, messages: list[Message], answer_id: int, start: str
) -> AsyncIterator[str]:
    started = time.monotonic()
    thinking_from = thinking_to = None
    text, thinking = [], []
    status, error = "stopped", None

    def result() -> dict:
        end = time.monotonic()
        return {
            "content": without_nul("".join(text)),
            "thinking": without_nul("".join(thinking)),
            "status": status,
            "error": error,
            "thinking_ms": int(((thinking_to or end) - thinking_from) * 1000) if thinking_from else 0,
            "duration_ms": int((end - started) * 1000),
        }

    try:
        yield start
        async with aclosing(endpoints.stream_chat(target, messages, "chat")) as chunks:
            async for chunk in chunks:
                if chunk.thinking:
                    thinking_from = thinking_from or time.monotonic()
                    thinking.append(chunk.thinking)
                    yield event("thinking", text=chunk.thinking)
                if chunk.text:
                    if thinking_from and not thinking_to:
                        thinking_to = time.monotonic()
                    text.append(chunk.text)
                    yield event("text", text=chunk.text)
                if chunk.done:
                    status = "truncated" if chunk.truncated else "complete"
    except AppError as exc:
        status, error = "failed", exc.message
    except Exception:
        log.exception("Chat answer %s crashed", answer_id)
        status, error = "failed", "Something went wrong. Try again."
    finally:
        final = result()
        await asyncio.shield(_finish(answer_id, final))  # Still saved when the person stops or leaves.
    yield event("done", **{k: final[k] for k in ("status", "error", "thinking_ms", "duration_ms")})


async def _finish(answer_id: int, values: dict) -> None:
    async with SessionLocal() as db:
        await db.execute(update(ChatMessage).where(ChatMessage.id == answer_id).values(**values))
        await db.commit()
