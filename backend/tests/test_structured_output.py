import json

import pytest

from app.providers.base import ChatChunk, Message, ModelCall
from app.providers.ollama import OllamaProvider
from tests.test_endpoints import picture

SCHEMA = {"type": "object", "properties": {"total": {"type": "number"}}, "required": ["total"]}
CHAT = "/v1/chat/completions"
HELLO = [{"role": "user", "content": "Hi"}]


async def ocr(admin, headers, data=None, **fields):
    return await admin.post("/v1/ocr", files={"file": ("a", data or picture())}, data=fields, headers=headers)


async def test_ocr_prompt_replaces_the_admins(admin, make_key, fake):
    headers, _ = await make_key()
    await ocr(admin, headers)
    await ocr(admin, headers, prompt="Only the total.")
    (_, first, _), (call, second, _) = fake.seen
    assert first[0].content != "Only the total." and second[0].content == "Only the total."
    assert call.format is None


async def test_ocr_returns_json_for_each_page(admin, make_key, fake):
    headers, _ = await make_key()
    fake.replies = [ChatChunk(text='{"total": 9.5}'), ChatChunk(text='{"total": 9', truncated=True)]
    pdf = picture((300, 400), "PDF", pages=2)
    pages = (await ocr(admin, headers, pdf, prompt="Find the total.", json_schema=json.dumps(SCHEMA))).json()["pages"]
    assert [(p["data"], p["complete"]) for p in pages] == [({"total": 9.5}, True), (None, False)]
    call, messages, _ = fake.seen[0]
    assert call.format == SCHEMA
    assert messages[0].content.startswith("Find the total.") and '"total"' in messages[0].content


@pytest.mark.parametrize("text", ["not json", '{"total": NaN}', '{"total": "\\ud83d"}', "[" * 100_000])
async def test_unusable_json_becomes_null(admin, make_key, fake, text):
    headers, _ = await make_key()
    fake.replies = [ChatChunk(text=text)]
    response = await ocr(admin, headers, json_schema=json.dumps(SCHEMA))
    assert response.status_code == 200 and response.json()["pages"][0]["data"] is None


@pytest.mark.parametrize("schema", ["nope", "[]", "{}", '"text"', "[" * 15_000])
async def test_bad_schema_is_refused_before_the_model_runs(admin, make_key, fake, schema):
    headers, _ = await make_key()
    response = await ocr(admin, headers, json_schema=schema)
    assert response.status_code == 422 and response.json()["error"]["code"] == "bad_json_schema"
    assert not fake.seen


async def test_chat_response_format(admin, make_key, fake):
    headers, _ = await make_key()

    async def ask(response_format):
        body = {"messages": HELLO, "response_format": response_format}
        return await admin.post(CHAT, json=body, headers=headers)

    assert (await ask({"type": "json_schema", "json_schema": {"name": "a", "schema": SCHEMA}})).status_code == 200
    assert (await ask({"type": "json_object"})).status_code == 200
    assert (await ask({"type": "text"})).status_code == 200
    assert [call.format for call, _, _ in fake.seen] == [SCHEMA, "json", None]
    assert (await ask({"type": "json_schema"})).json()["error"]["code"] == "bad_response_format"


async def test_ollama_is_sent_the_format(monkeypatch):
    import httpx

    sent = []

    def answer(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, text='{"message": {"content": "{}"}, "done": true}\n')

    provider = OllamaProvider("http://ollama")
    monkeypatch.setattr(
        provider,
        "_client",
        lambda _: httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(answer)),
    )
    for wanted in (SCHEMA, None):
        await provider.chat(ModelCall("m", 512, 10, None, "5m", 5, wanted), [Message("user", "Hi")])
    assert sent[0]["format"] == SCHEMA and "format" not in sent[1]
