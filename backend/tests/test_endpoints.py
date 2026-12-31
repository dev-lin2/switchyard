import base64
import io
import json

from PIL import Image

from app.providers.base import ChatChunk


def picture(size=(3000, 1000), fmt="PNG", pages=1) -> bytes:
    out = io.BytesIO()
    image = Image.new("RGB", size, "white")
    extra = {"save_all": True, "append_images": [image] * (pages - 1)} if pages > 1 else {}
    image.save(out, fmt, **extra)
    return out.getvalue()


async def test_chat_uses_configured_model_and_limit(admin, make_key, fake):
    headers, _ = await make_key()
    body = {"model": "chat", "messages": [{"role": "user", "content": "hi"}], "max_tokens": 999999}
    data = (await admin.post("/v1/chat/completions", json=body, headers=headers)).json()
    assert data["choices"][0]["message"]["content"] == "hello"
    assert data["model"] == "fake-chat" and data["usage"]["total_tokens"] == 5
    assert fake.seen[0][0].num_predict == 2048
    log = (await admin.get("/api/logs")).json()[0]
    assert (log["source"], log["task"], log["status"]) == ("app", "chat", "ok")


async def test_chat_streams(admin, make_key):
    headers, _ = await make_key()
    body = {"messages": [{"role": "user", "content": [{"type": "text", "text": "hi"}]}], "stream": True}
    text = (await admin.post("/v1/chat/completions", json=body, headers=headers)).text
    events = [line[6:] for line in text.splitlines() if line.startswith("data: ")]
    assert events[-1] == "[DONE]"
    assert "".join(json.loads(e)["choices"][0]["delta"].get("content", "") for e in events[:-1]) == "hello"


async def test_ocr_image_is_resized(admin, make_key, fake):
    headers, _ = await make_key()
    response = await admin.post("/v1/ocr", files={"file": ("a.png", picture())}, headers=headers)
    assert response.status_code == 200 and response.json()["text"] == "hello"
    sent = fake.seen[0][1][0]
    assert sent.content == "Text Recognition:"
    assert Image.open(io.BytesIO(base64.b64decode(sent.images[0]))).size == (2048, 683)


async def test_ocr_pdf_pages_and_truncation(admin, make_key, fake):
    headers, _ = await make_key()
    fake.replies = [ChatChunk(text="one"), ChatChunk(text="two", truncated=True)]
    pdf = picture((300, 400), "PDF", pages=2)
    data = (await admin.post("/v1/ocr", files={"file": ("a.pdf", pdf)}, headers=headers)).json()
    assert data["text"] == "one\n\ntwo" and data["complete"] is False
    assert [p["complete"] for p in data["pages"]] == [True, False]


async def test_ocr_rejects_bad_files(admin, make_key):
    headers, _ = await make_key()
    for data, status in ((b"not an image", 415), (b"", 422), (b"%PDF-1.7 broken", 422)):
        response = await admin.post("/v1/ocr", files={"file": ("x", data)}, headers=headers)
        assert response.status_code == status, data
    await admin.put("/api/settings", json={"max_upload_mb": 1})
    response = await admin.post("/v1/ocr", files={"file": ("x", b"0" * 1_100_000)}, headers=headers)
    assert response.status_code == 413


async def test_provider_key_is_never_returned(admin):
    provider = (await admin.get("/api/providers")).json()[0]
    body = {"name": "P", "type": "ollama", "base_url": provider["base_url"], "api_key": "secret-value"}
    saved = await admin.put(f"/api/providers/{provider['id']}", json=body)
    assert saved.json()["has_api_key"] and "secret-value" not in saved.text
    moved = {"name": "P", "type": "ollama", "base_url": "http://elsewhere:1"}
    assert (await admin.put(f"/api/providers/{provider['id']}", json=moved)).status_code == 422


async def test_cannot_delete_model_in_use(admin):
    model = (await admin.get("/api/models")).json()[0]
    assert (await admin.delete(f"/api/models/{model['id']}")).status_code == 409


async def test_disabled_endpoint(admin, make_key):
    headers, _ = await make_key()
    await admin.put("/api/endpoints/chat", json={"model_id": None})
    body = {"messages": [{"role": "user", "content": "hi"}]}
    assert (await admin.post("/v1/chat/completions", json=body, headers=headers)).status_code == 503


async def test_health_and_host_metrics(admin):
    metrics = {
        "hostname": "mac",
        "cpu_percent": 1,
        "ram_used_bytes": 1,
        "ram_total_bytes": 2,
        "disk_used_bytes": 1,
        "disk_total_bytes": 2,
    }
    assert (await admin.post("/api/host-metrics", json=metrics)).status_code == 401
    ok = await admin.post("/api/host-metrics", json=metrics, headers={"Authorization": "Bearer host-token"})
    assert ok.status_code == 204
    data = (await admin.get("/api/health/overview")).json()
    assert data["host"]["hostname"] == "mac" and not data["host_stale"] and data["providers"][0]["reachable"]
