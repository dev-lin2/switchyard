from datetime import timedelta

from app.core.db import SessionLocal, now
from app.modules.endpoints.models import RequestLog


async def add(source="app", model="m", status="ok", minutes_ago=5):
    async with SessionLocal() as db:
        created = now() - timedelta(minutes=minutes_ago)
        db.add(RequestLog(source=source, task="chat", model=model, status=status, duration_ms=1000, created_at=created))
        await db.commit()


async def test_logs_can_be_filtered(admin):
    await add("app", "a", "ok")
    await add("app", "b", "model_timeout")
    await add("chat", "a", "cancelled")
    await add("chat", "a", "truncated")

    async def statuses(query):
        return [row["status"] for row in (await admin.get(f"/api/logs?{query}")).json()]

    assert await statuses("source=app") == ["model_timeout", "ok"]
    assert await statuses("model=a&source=chat") == ["truncated", "cancelled"]
    assert await statuses("result=problem") == ["truncated", "model_timeout"]
    assert await statuses("result=cancelled") == ["cancelled"]
    assert (await admin.get("/api/logs?result=nonsense")).status_code == 422
    assert (await admin.get("/api/logs/filters")).json() == {"sources": ["app", "chat"], "models": ["a", "b"]}


async def test_overview_counts_by_hour(admin):
    await add(minutes_ago=5)
    await add(minutes_ago=10, status="model_timeout")
    await add(minutes_ago=90)
    await add(minutes_ago=60 * 25)
    data = (await admin.get("/api/health/overview")).json()["requests_24h"]
    assert (data["total"], data["problems"], len(data["hours"])) == (3, 1, 24)
    assert [(h["total"], h["problems"]) for h in data["hours"][-2:]] == [(1, 0), (2, 1)]
    assert sum(h["total"] for h in data["hours"]) == 3


async def test_older_logs_come_page_by_page(admin):
    for model in ("a", "b", "c"):
        await add(model=model)
    newest = (await admin.get("/api/logs")).json()[0]
    assert [row["model"] for row in (await admin.get(f"/api/logs?before={newest['id']}")).json()] == ["b", "a"]
