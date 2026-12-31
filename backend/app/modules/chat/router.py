"""Personal chat. Any signed-in user may change their own chats, and nobody can open someone else's."""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.core.errors import AppError
from app.core.limits import chat_messages
from app.core.schemas import Id
from app.modules.auth.deps import CurrentUser, Db
from app.modules.chat import service
from app.modules.chat.models import Conversation
from app.modules.chat.schemas import (
    ChatModelOut,
    ConversationDetail,
    ConversationOut,
    ConversationPatch,
    MessageIn,
    MessageOut,
)
from app.modules.endpoints.models import Endpoint, Model

router = APIRouter(prefix="/api/chat", tags=["chat"])
MESSAGES_PER_MINUTE = 30


@router.get("/models", response_model=list[ChatModelOut])
async def chat_models(_: CurrentUser, db: Db):
    routes = {e.task: e.model_id for e in (await db.scalars(select(Endpoint))).all()}
    default = routes.get("chat")
    models = (await db.scalars(select(Model).order_by(Model.name))).all()
    return [
        ChatModelOut(id=m.id, name=m.name, is_default=m.id == default)
        for m in models
        if m.available and (m.id == default or m.id != routes.get("image_to_text"))
    ]


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(user: CurrentUser, db: Db):
    query = select(Conversation).where(Conversation.user_id == user.id)
    return (await db.scalars(query.order_by(Conversation.updated_at.desc()).limit(200))).all()


@router.get("/conversations/{id_}", response_model=ConversationDetail)
async def read_conversation(id_: Id, user: CurrentUser, db: Db):
    row = await service.get_conversation(db, id_, user.id)
    messages = [MessageOut.model_validate(m) for m in await service.list_messages(db, row.id)]
    return ConversationDetail(**ConversationOut.model_validate(row).model_dump(), messages=messages)


@router.patch("/conversations/{id_}", response_model=ConversationOut)
async def rename_conversation(id_: Id, body: ConversationPatch, user: CurrentUser, db: Db):
    row = await service.get_conversation(db, id_, user.id)
    row.title = body.title
    await db.commit()
    return row


@router.delete("/conversations/{id_}", status_code=204)
async def delete_conversation(id_: Id, user: CurrentUser, db: Db):
    await db.delete(await service.get_conversation(db, id_, user.id))
    await db.commit()


async def _send(db, user, conversation_id: int | None, body: MessageIn) -> StreamingResponse:
    bucket = str(user.id)
    if chat_messages.count(bucket, 60) >= MESSAGES_PER_MINUTE:
        raise AppError(429, "rate_limited", "You are sending messages too quickly. Try again in a minute.")
    chat_messages.add(bucket)
    events = await service.send(db, user.id, conversation_id, body.content, body.model_id)
    return StreamingResponse(
        events,
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/conversations")
async def start_conversation(body: MessageIn, user: CurrentUser, db: Db):
    """Starts a chat with its first message and streams the answer."""
    return await _send(db, user, None, body)


@router.post("/conversations/{id_}/messages")
async def send_message(id_: Id, body: MessageIn, user: CurrentUser, db: Db):
    return await _send(db, user, id_, body)
