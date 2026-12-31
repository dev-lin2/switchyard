import os
import tempfile

from cryptography.fernet import Fernet

_dir = tempfile.mkdtemp()
os.environ |= {
    "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", f"sqlite+aiosqlite:///{_dir}/test.db"),
    "ENCRYPTION_KEY": Fernet.generate_key().decode(),
    "ADMIN_EMAIL": "admin@example.com",
    "ADMIN_PASSWORD": "correct-horse-battery",
    "CHAT_MODEL": "fake-chat",
    "HOST_METRICS_TOKEN": "host-token",
}

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.core.db import Base, engine  # noqa: E402
from app.core.limits import api_key_requests, chat_messages, file_uploads, login_failures  # noqa: E402
from app.main import app  # noqa: E402
from app.providers import registry  # noqa: E402
from app.providers.base import ChatChunk, Provider  # noqa: E402
from app.seed import seed  # noqa: E402

HEADERS = {"X-Requested-With": "test"}


class FakeProvider(Provider):
    """Plays back scripted replies and records what it was sent."""

    replies: list[ChatChunk] = []
    seen: list = []

    async def stream(self, call, messages, tools=None):
        FakeProvider.seen.append((call, list(messages), tools))
        reply = FakeProvider.replies.pop(0) if FakeProvider.replies else ChatChunk(text="hello")
        if reply.thinking:
            yield ChatChunk(thinking=reply.thinking)
        yield ChatChunk(text=reply.text, tool_calls=reply.tool_calls)
        yield ChatChunk(done=True, truncated=reply.truncated, prompt_tokens=3, completion_tokens=2)

    async def list_models(self):
        return ["fake-chat"]


@pytest.fixture(autouse=True)
async def database(monkeypatch):
    monkeypatch.setitem(registry.PROVIDERS, "ollama", FakeProvider)
    FakeProvider.replies, FakeProvider.seen = [], []
    login_failures._hits.clear()
    api_key_requests._hits.clear()
    chat_messages._hits.clear()
    file_uploads._hits.clear()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    await seed()
    yield
    await engine.dispose()


@pytest.fixture
def fake():
    return FakeProvider


@pytest.fixture
async def client():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test", headers=HEADERS) as c:
        yield c


@pytest.fixture
async def admin(client):
    body = {"email": "admin@example.com", "password": "correct-horse-battery"}
    assert (await client.post("/api/auth/login", json=body)).status_code == 200
    return client


@pytest.fixture
async def make_key(admin):
    async def make(name="app", scopes=("chat", "coding", "image_to_text", "agents"), limit=60, models=()):
        body = {"name": name, "scopes": list(scopes), "model_ids": list(models), "rate_limit_per_minute": limit}
        key = (await admin.post("/api/keys", json=body)).json()
        return {"Authorization": f"Bearer {key['key']}"}, key

    return make
