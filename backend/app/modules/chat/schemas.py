from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, StringConstraints

from app.core.schemas import Id, Out


def without_nul(value):
    """Postgres cannot store this character."""
    return value.replace("\0", "") if isinstance(value, str) else value


class ChatModelOut(BaseModel):
    id: int
    name: str
    is_default: bool


class ConversationPatch(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ConversationOut(Out):
    id: int
    title: str
    model_id: int | None
    updated_at: datetime


class MessageIn(BaseModel):
    content: Annotated[
        str,
        BeforeValidator(without_nul),
        StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000),
    ]
    model_id: Id


class MessageOut(Out):
    id: int
    role: str
    content: str
    thinking: str
    model: str | None
    status: str
    error: str | None
    thinking_ms: int
    duration_ms: int


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]
