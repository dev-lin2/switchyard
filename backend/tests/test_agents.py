import asyncio

import pytest
from pydantic import BaseModel

from app.providers.base import ChatChunk, ToolCall
from app.tools import registry
from app.tools.builtin import UenArgs, check_uen_format
from app.worker import claim_run, process_run


@pytest.fixture
async def agent(admin):
    model = (await admin.get("/api/models")).json()[0]
    body = {
        "name": "Helper",
        "instructions": "Help.",
        "model_id": model["id"],
        "max_steps": 3,
        "tools": ["check_uen_format"],
    }
    return (await admin.post("/api/agents", json=body)).json()


async def start(admin, agent, headers=None) -> int:
    prefix = "/v1" if headers else "/api"
    url = f"{prefix}/agents/{agent['id']}/runs"
    response = await admin.post(url, json={"input": "go"}, headers=headers)
    assert response.status_code == 202
    return response.json()["id"]


async def finish(admin) -> dict:
    run_id = await claim_run()
    await process_run(run_id)
    return (await admin.get(f"/api/runs/{run_id}")).json()


async def test_agent_uses_a_tool_then_answers(admin, agent, fake):
    fake.replies = [
        ChatChunk(tool_calls=[ToolCall("check_uen_format", {"uen": "201912345K"})]),
        ChatChunk(text="Valid."),
    ]
    await start(admin, agent)
    run = await finish(admin)
    assert run["status"] == "succeeded" and run["output"] == "Valid."
    assert [s["type"] for s in run["steps"]] == ["model", "tool", "model"]
    assert '"valid_format": true' in run["steps"][1]["content"]["output"]


async def test_tool_not_on_the_list_and_bad_arguments(admin, agent, fake):
    fake.replies = [ChatChunk(tool_calls=[ToolCall("current_time", {}), ToolCall("check_uen_format", {})])]
    await start(admin, agent)
    run = await finish(admin)
    assert [s["content"]["ok"] for s in run["steps"] if s["type"] == "tool"] == [False, False]
    assert run["status"] == "succeeded"


async def test_high_risk_tool_is_blocked(admin, agent, fake, monkeypatch):
    called = []

    async def send(_):
        called.append(1)

    class NoArgs(BaseModel):
        pass

    monkeypatch.setitem(registry.TOOLS, "send", registry.Tool("send", "Send", NoArgs, "high", send))
    await admin.put(f"/api/agents/{agent['id']}", json=agent | {"tools": ["send"]})
    fake.replies = [ChatChunk(tool_calls=[ToolCall("send", {})])]
    await start(admin, agent)
    run = await finish(admin)
    assert run["steps"][1]["content"]["output"].startswith("Blocked") and not called


async def test_step_limit(admin, agent, fake):
    fake.replies = [ChatChunk(tool_calls=[ToolCall("check_uen_format", {"uen": "x"})]) for _ in range(5)]
    await start(admin, agent)
    run = await finish(admin)
    assert run["status"] == "failed" and "3 steps" in run["error"]


async def test_cancel_queued_and_running(admin, agent, monkeypatch, fake):
    run_id = await start(admin, agent)
    assert (await admin.post(f"/api/runs/{run_id}/cancel")).json()["status"] == "cancelled"
    assert await claim_run() is None

    async def hang(self, *_):
        await asyncio.sleep(60)
        yield ChatChunk(done=True)

    monkeypatch.setattr(fake, "stream", hang)
    run_id = await start(admin, agent)
    worker = asyncio.create_task(process_run(await claim_run()))
    await asyncio.sleep(0.1)
    assert (await admin.post(f"/api/runs/{run_id}/cancel")).json()["status"] == "cancelling"
    await asyncio.wait_for(worker, 10)
    assert (await admin.get(f"/api/runs/{run_id}")).json()["status"] == "cancelled"


async def test_apps_only_see_their_own_runs(admin, agent, make_key):
    mine, _ = await make_key("one")
    other, _ = await make_key("two")
    run_id = await start(admin, agent, mine)
    assert (await admin.get(f"/v1/runs/{run_id}", headers=mine)).status_code == 200
    assert (await admin.get(f"/v1/runs/{run_id}", headers=other)).status_code == 404


@pytest.mark.parametrize("uen,valid", [("201912345K", True), ("12345678A", True), ("T08LL1234A", True), ("abc", False)])
async def test_uen_format(uen, valid):
    assert (await check_uen_format(UenArgs(uen=uen)))["valid_format"] is valid
