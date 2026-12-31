import json
from datetime import timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.exc import DBAPIError

from app.core.db import SessionLocal, now
from app.modules.chat import service
from app.modules.chat.models import ChatMessage, Conversation
from app.providers.base import ChatChunk, ProviderError
from app.worker import housekeeping

URL = "/api/chat/conversations"


async def model_id(client) -> int:
    return next(m["id"] for m in (await client.get("/api/chat/models")).json() if m["is_default"])


async def ask(client, text="hi", chat=None, model=None):
    body = {"content": text, "model_id": model or await model_id(client)}
    response = await client.post(f"{URL}/{chat}/messages" if chat else URL, json=body)
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.text.splitlines()]


async def sign_in_as_viewer(admin):
    body = {"email": "viewer@example.com", "password": "a-long-password"}
    await admin.post("/api/users", json=body)
    await admin.post("/api/auth/login", json=body)


async def test_streams_thinking_then_text_and_saves_both(admin, fake):
    fake.replies = [ChatChunk(thinking="hmm", text="hello")]
    events = await ask(admin, "What is an accrual?")
    assert [e["type"] for e in events] == ["start", "thinking", "text", "done"]
    chat = (await admin.get(f"{URL}/{events[0]['conversation']['id']}")).json()
    assert chat["title"] == "What is an accrual?"
    question, answer = chat["messages"]
    assert (question["role"], question["content"]) == ("user", "What is an accrual?")
    assert (answer["content"], answer["thinking"], answer["status"]) == ("hello", "hmm", "complete")
    assert answer["model"] == "fake-chat"


async def test_follow_up_sends_history_without_thinking(admin, fake):
    fake.replies = [ChatChunk(thinking="secret", text="one")]
    chat = (await ask(admin, "first"))[0]["conversation"]["id"]
    await ask(admin, "second", chat)
    assert [(m.role, m.content) for m in fake.seen[1][1]] == [
        ("user", "first"),
        ("assistant", "one"),
        ("user", "second"),
    ]


async def test_viewer_can_chat_but_chats_are_private(admin):
    admins_chat = (await ask(admin))[0]["conversation"]["id"]
    await sign_in_as_viewer(admin)
    assert (await admin.get(URL)).json() == []
    body = {"content": "x", "model_id": await model_id(admin)}
    path = f"{URL}/{admins_chat}"
    assert (await admin.get(path)).status_code == 404
    assert (await admin.patch(path, json={"title": "x"})).status_code == 404
    assert (await admin.delete(path)).status_code == 404
    assert (await admin.post(f"{path}/messages", json=body)).status_code == 404
    viewers_chat = (await ask(admin))[0]["conversation"]["id"]
    # An admin cannot open a viewer's chat either.
    await admin.post("/api/auth/login", json={"email": "admin@example.com", "password": "correct-horse-battery"})
    assert (await admin.get(f"{URL}/{viewers_chat}")).status_code == 404


async def test_rename_and_delete(admin):
    path = f"{URL}/{(await ask(admin))[0]['conversation']['id']}"
    assert (await admin.patch(path, json={"title": " New "})).json()["title"] == "New"
    assert (await admin.delete(path)).status_code == 204
    assert (await admin.get(path)).status_code == 404


async def test_picker_hides_ocr_and_disabled_models(admin):
    models = (await admin.get("/api/models")).json()
    chat = next(m for m in models if m["name"] == "fake-chat")
    assert [m["name"] for m in (await admin.get("/api/chat/models")).json()] == ["fake-chat"]
    await admin.put(f"/api/models/{chat['id']}", json=chat | {"enabled": False})
    assert (await admin.get("/api/chat/models")).json() == []
    response = await admin.post(URL, json={"content": "hi", "model_id": chat["id"]})
    assert response.status_code == 422
    assert (await admin.get(URL)).json() == []  # Nothing is saved when the model cannot be used.


async def test_model_failure_is_shown_and_saved(admin, fake, monkeypatch):
    async def broken(self, call, messages, tools=None):
        yield ChatChunk(text="par")
        raise ProviderError("The model broke.")

    monkeypatch.setattr(fake, "stream", broken)
    events = await ask(admin)
    assert (events[-1]["status"], events[-1]["error"]) == ("failed", "The model broke.")
    answer = (await admin.get(f"{URL}/{events[0]['conversation']['id']}")).json()["messages"][1]
    assert (answer["content"], answer["status"], answer["error"]) == ("par", "failed", "The model broke.")


async def test_stopping_keeps_what_was_written(admin):
    me = (await admin.get("/api/auth/me")).json()
    async with SessionLocal() as db:
        events = await service.send(db, me["id"], None, "hi", await model_id(admin))
    start = json.loads(await anext(events))
    assert json.loads(await anext(events))["type"] == "text"
    await events.aclose()
    answer = (await admin.get(f"{URL}/{start['conversation']['id']}")).json()["messages"][1]
    assert (answer["content"], answer["status"]) == ("hello", "stopped")
    assert (await admin.get("/api/logs")).json()[0]["status"] == "cancelled"


async def test_logs_hold_no_chat_text(admin):
    await ask(admin, "very-private-words")
    logs = await admin.get("/api/logs")
    assert logs.json()[0]["source"] == "chat" and "very-private-words" not in logs.text


async def test_rate_limit(admin, monkeypatch):
    monkeypatch.setattr("app.modules.chat.router.MESSAGES_PER_MINUTE", 1)
    await ask(admin)
    body = {"content": "hi", "model_id": await model_id(admin)}
    assert (await admin.post(URL, json=body)).status_code == 429


async def test_chat_task_prompt_and_switch_apply(admin, fake):
    model = await model_id(admin)
    await admin.put("/api/endpoints/chat", json={"model_id": model, "prompt": "Be formal."})
    await ask(admin)
    assert [(m.role, m.content) for m in fake.seen[-1][1]] == [("system", "Be formal."), ("user", "hi")]
    await admin.put("/api/endpoints/chat", json={"model_id": model, "enabled": False})
    assert (await admin.post(URL, json={"content": "hi", "model_id": model})).status_code == 503


async def test_failed_save_does_not_reveal_the_text(admin):
    async with SessionLocal() as db:
        db.add(ChatMessage(conversation_id=1, role=None, content="PRIVATE-TEXT"))
        with pytest.raises(DBAPIError) as caught:
            await db.commit()
    assert "PRIVATE-TEXT" not in str(caught.value)


async def test_nul_characters_are_removed(admin, fake):
    fake.replies = [ChatChunk(text="a\0b")]
    chat = (await ask(admin, "x\0y"))[0]["conversation"]["id"]
    assert [m["content"] for m in (await admin.get(f"{URL}/{chat}")).json()["messages"]] == ["xy", "ab"]


async def test_retention_setting_is_used(admin):
    chat = (await ask(admin))[0]["conversation"]["id"]
    async with SessionLocal() as db:
        await db.execute(update(Conversation).values(updated_at=now() - timedelta(days=10)))
        await db.commit()
    await housekeeping()
    assert (await admin.get(f"{URL}/{chat}")).status_code == 200
    settings = (await admin.get("/api/settings")).json()
    await admin.put("/api/settings", json=settings | {"chat_retention_days": 5})
    await housekeeping()
    assert (await admin.get(f"{URL}/{chat}")).status_code == 404


async def test_old_chats_are_deleted(admin):
    old = (await ask(admin, "old"))[0]["conversation"]["id"]
    await ask(admin, "new")
    async with SessionLocal() as db:
        await db.execute(
            update(Conversation).where(Conversation.id == old).values(updated_at=now() - timedelta(days=91))
        )
        await db.commit()
    await housekeeping()
    assert [c["title"] for c in (await admin.get(URL)).json()] == ["new"]
