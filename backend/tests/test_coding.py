import json

from app.providers.base import ChatChunk, ToolCall
from app.providers.ollama import _message

URL = "/v1/chat/completions"
TOOL = {"type": "function", "function": {"name": "read_file", "parameters": {"type": "object", "properties": {}}}}
USER = {"role": "user", "content": "Read a.py"}


async def set_up_coding(admin) -> None:
    model = next(m for m in (await admin.get("/api/models")).json() if m["name"] == "fake-chat")
    body = {k: v for k, v in model.items() if k != "id"} | {"name": "fake-coder"}
    coder = (await admin.post("/api/models", json=body)).json()
    response = await admin.put("/api/endpoints/coding", json={"model_id": coder["id"]})
    assert response.status_code == 200


def events(text: str) -> list[dict]:
    lines = [line[6:] for line in text.splitlines() if line.startswith("data: ")]
    assert lines[-1] == "[DONE]"
    return [json.loads(line) for line in lines[:-1]]


async def test_model_name_picks_the_task(admin, make_key):
    await set_up_coding(admin)
    headers, _ = await make_key()
    for name, expected in (("coding", "fake-coder"), ("chat", "fake-chat"), (None, "fake-chat")):
        data = (await admin.post(URL, json={"model": name, "messages": [USER]}, headers=headers)).json()
        assert data["model"] == expected, name
    assert [m["id"] for m in (await admin.get("/v1/models", headers=headers)).json()["data"]] == ["chat", "coding"]


async def test_key_scopes_are_separate(admin, make_key):
    await set_up_coding(admin)
    headers, _ = await make_key(scopes=["coding"])
    assert (await admin.post(URL, json={"model": "chat", "messages": [USER]}, headers=headers)).status_code == 403
    data = (await admin.post(URL, json={"messages": [USER]}, headers=headers)).json()
    assert data["model"] == "fake-coder"
    assert [m["id"] for m in (await admin.get("/v1/models", headers=headers)).json()["data"]] == ["coding"]
    headers, _ = await make_key("chat only", scopes=["chat"])
    assert (await admin.post(URL, json={"model": "coding", "messages": [USER]}, headers=headers)).status_code == 403
    headers, _ = await make_key("ocr only", scopes=["image_to_text"])
    assert (await admin.get("/v1/models", headers=headers)).json()["data"] == []
    assert (await admin.post(URL, json={"messages": [USER]}, headers=headers)).status_code == 422


async def test_coding_without_a_model_or_turned_off(admin, make_key):
    headers, _ = await make_key()
    body = {"model": "coding", "messages": [USER]}
    assert (await admin.post(URL, json=body, headers=headers)).json()["error"]["code"] == "not_configured"
    await admin.put("/api/endpoints/coding", json={"model_id": None, "enabled": False})
    assert (await admin.post(URL, json=body, headers=headers)).json()["error"]["code"] == "endpoint_disabled"


async def test_tool_round_trip(admin, make_key, fake):
    headers, _ = await make_key()
    fake.replies = [ChatChunk(tool_calls=[ToolCall("read_file", {"path": "a.py"})]), ChatChunk(text="It prints hi.")]
    body = {"messages": [USER], "tools": [TOOL]}
    choice = (await admin.post(URL, json=body, headers=headers)).json()["choices"][0]
    assert choice["finish_reason"] == "tool_calls" and choice["message"]["content"] is None
    call = choice["message"]["tool_calls"][0]
    assert call["function"]["name"] == "read_file" and json.loads(call["function"]["arguments"]) == {"path": "a.py"}
    assert fake.seen[0][2][0]["name"] == "read_file"

    result = {"role": "tool", "tool_call_id": call["id"], "content": "print('hi')"}
    body["messages"] = [{"role": "developer", "content": "Be brief."}, USER, choice["message"], result]
    choice = (await admin.post(URL, json=body, headers=headers)).json()["choices"][0]
    assert (choice["message"]["content"], choice["finish_reason"]) == ("It prints hi.", "stop")
    system, _, assistant, tool = fake.seen[1][1]
    assert system.role == "system" and assistant.tool_calls[0].arguments == {"path": "a.py"}
    assert _message(tool) == {"role": "tool", "content": "print('hi')", "tool_name": "read_file"}


async def test_tools_stream_with_thinking_and_usage(admin, make_key, fake):
    headers, _ = await make_key()
    calls = [ToolCall("read_file", {"path": "a"}), ToolCall("read_file", {"path": "b"})]
    fake.replies = [ChatChunk(thinking="hmm", tool_calls=calls)]
    body = {"messages": [USER], "tools": [TOOL], "stream": True, "stream_options": {"include_usage": True}}
    data = events((await admin.post(URL, json=body, headers=headers)).text)
    assert data[-1]["choices"] == [] and data[-1]["usage"]["total_tokens"] == 5
    deltas = [e["choices"][0]["delta"] for e in data[:-1]]
    assert any(d.get("reasoning_content") == "hmm" for d in deltas)
    sent = next(d["tool_calls"] for d in deltas if "tool_calls" in d)
    assert [c["index"] for c in sent] == [0, 1] and sent[0]["id"] != sent[1]["id"]
    assert data[-2]["choices"][0]["finish_reason"] == "tool_calls"


async def test_bad_tool_input_is_explained(admin, make_key, fake):
    headers, _ = await make_key()
    broken = {"role": "assistant", "tool_calls": [{"id": "1", "function": {"name": "x", "arguments": "{oops"}}]}
    cases = (
        ({"messages": [USER, broken]}, "bad_tool_call"),
        ({"messages": [{"role": "tool", "tool_call_id": "9", "content": "x"}]}, "bad_tool_result"),
        ({"messages": [USER], "tools": [TOOL], "tool_choice": "required"}, "tool_choice_unsupported"),
    )
    for body, code in cases:
        response = await admin.post(URL, json=body, headers=headers)
        assert (response.status_code, response.json()["error"]["code"]) == (422, code)
    await admin.post(URL, json={"messages": [USER], "tools": [TOOL], "tool_choice": "none"}, headers=headers)
    assert fake.seen[-1][2] is None
