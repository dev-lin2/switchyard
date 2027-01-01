import json

from app.providers.base import ChatChunk, ProviderError
from tests.test_endpoints import picture

URL = "/api/image-to-text"


async def read(client, data: bytes) -> list[dict]:
    response = await client.post(URL, files={"file": ("a", data)})
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.text.splitlines()]


async def test_pages_arrive_one_by_one(admin, fake):
    fake.replies = [ChatChunk(text="one"), ChatChunk(text="two", truncated=True)]
    events = await read(admin, picture((300, 400), "PDF", pages=2))
    assert events == [
        {"type": "start", "pages": 2, "model": "glm-ocr"},
        {"type": "page", "page": 1, "text": "one", "complete": True, "source": "model"},
        {"type": "page", "page": 2, "text": "two", "complete": False, "source": "model"},
        {"type": "done"},
    ]


async def test_finished_pages_survive_a_failure(admin, fake, monkeypatch):
    calls = 0

    async def fails_on_page_two(self, call, messages, tools=None):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ProviderError("The model broke.")
        yield ChatChunk(text="one")
        yield ChatChunk(done=True)

    monkeypatch.setattr(fake, "stream", fails_on_page_two)
    events = await read(admin, picture((300, 400), "PDF", pages=3))
    assert [e["type"] for e in events] == ["start", "page", "error"]
    assert events[1]["text"] == "one" and events[2]["message"] == "The model broke."


async def test_viewers_can_use_it_but_not_strangers(admin):
    viewer = {"email": "viewer@example.com", "password": "a-long-password"}
    await admin.post("/api/users", json=viewer)
    await admin.post("/api/auth/logout")
    assert (await admin.post(URL, files={"file": ("a", picture())})).status_code == 401
    await admin.post("/api/auth/login", json=viewer)
    assert (await read(admin, picture()))[-1] == {"type": "done"}


async def test_bad_files_limits_and_switch(admin, monkeypatch):
    assert (await admin.post(URL, files={"file": ("a", b"nope")})).status_code == 415
    await admin.put("/api/settings", json={"max_upload_mb": 1})
    assert (await admin.post(URL, files={"file": ("a", b"0" * 1_100_000)})).status_code == 413
    await admin.put("/api/endpoints/image_to_text", json={"model_id": None, "enabled": False})
    assert (await admin.post(URL, files={"file": ("a", picture())})).status_code == 503
    monkeypatch.setattr("app.modules.image_to_text.router.FILES_PER_MINUTE", 3)
    assert (await admin.post(URL, files={"file": ("a", picture())})).status_code == 429


async def test_logs_hold_no_file_text(admin, fake):
    fake.replies = [ChatChunk(text="PRIVATE-TEXT")]
    await read(admin, picture())
    logs = await admin.get("/api/logs")
    assert logs.json()[0]["source"] == "image_to_text" and "PRIVATE-TEXT" not in logs.text


async def test_a_crash_does_not_leak_details(admin, fake, monkeypatch):
    async def crashes(self, *_):
        raise RuntimeError("secret detail")
        yield

    monkeypatch.setattr(fake, "stream", crashes)
    assert (await read(admin, picture()))[-1] == {"type": "error", "message": "Something went wrong. Try again."}
