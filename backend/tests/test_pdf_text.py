"""PDF pages that hold their own text skip the model. Pages where that text may be wrong do not."""

import json

import pytest

from app.modules.endpoints.documents import load_pages
from app.providers.base import ChatChunk

LINE = b"BT /F1 12 Tf 20 150 Td (Invoice INV-1042, total 179.85) Tj ET"


def pdf(*pages: bytes, extra: bytes = b"") -> bytes:
    """Each page is drawn by the given PDF commands. /Im is a 1 pixel picture, stretched by the commands."""
    kids = b" ".join(b"%d 0 R" % (10 + i * 2) for i in range(len(pages)))
    out = b"%PDF-1.4\n1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj\n"
    out += b"2 0 obj <</Type/Pages/Kids[%s]/Count %d>> endobj\n" % (kids, len(pages))
    out += b"3 0 obj <</Type/Font/Subtype/Type1/BaseFont/Helvetica>> endobj\n"
    out += b"4 0 obj <</Type/XObject/Subtype/Image/Width 1/Height 1/ColorSpace/DeviceGray/BitsPerComponent 8/Length 1>>"
    out += b"stream\n\x80\nendstream endobj\n"
    for i, commands in enumerate(pages):
        out += b"%d 0 obj <</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents %d 0 R" % (10 + i * 2, 11 + i * 2)
        out += b"/Resources<</Font<</F1 3 0 R>>/XObject<</Im 4 0 R>>>>%s>> endobj\n" % extra
        out += b"%d 0 obj <</Length %d>>stream\n%s\nendstream endobj\n" % (11 + i * 2, len(commands), commands)
    return out + b"trailer <</Root 1 0 R>>\n%%EOF"


def picture(width: int, height: int) -> bytes:
    return b" q %d 0 0 %d 0 0 cm /Im Do Q" % (width, height)


FORM = b"/Annots[<</Type/Annot/Subtype/Widget/FT/Tx/T(a)/V(Filled in)/Rect[10 10 90 30]>>]"
LINK = b"/Annots[<</Type/Annot/Subtype/Link/Rect[10 10 90 30]>>]"


@pytest.mark.parametrize(
    "file,uses_text",
    [
        pytest.param(pdf(LINE), True, id="text"),
        pytest.param(pdf(LINE + picture(60, 40)), True, id="text and a logo"),
        pytest.param(pdf(LINE, extra=LINK), True, id="text and a link"),
        pytest.param(pdf(LINE + picture(300, 200)), False, id="scan with hidden text"),
        pytest.param(pdf(LINE, extra=FORM), False, id="filled form"),
        pytest.param(pdf(b"BT /F1 12 Tf 20 20 Td (Page 1) Tj ET"), False, id="only a page number"),
        pytest.param(pdf(b""), False, id="nothing"),
    ],
)
async def test_which_pages_skip_the_model(file, uses_text):
    (page,) = await load_pages(file, 5, 1000, use_text=True)
    assert (page.text, page.image is None) == (("Invoice INV-1042, total 179.85", True) if uses_text else (None, False))


async def test_meaningless_symbols_are_not_used(monkeypatch):
    import pypdfium2

    monkeypatch.setattr(pypdfium2.PdfTextPage, "get_text_range", lambda _: "\ue001\ue002 words that look fine" * 3)
    (page,) = await load_pages(pdf(LINE), 5, 1000, use_text=True)
    assert page.text is None and page.image


async def ocr(admin, headers, file, **fields) -> dict:
    response = await admin.post("/v1/ocr", files={"file": ("a.pdf", file)}, data=fields, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def test_only_the_scanned_page_reaches_the_model(admin, make_key, fake):
    headers, _ = await make_key("my-app")
    fake.replies = [ChatChunk(text="from the model")]
    data = await ocr(admin, headers, pdf(LINE, picture(300, 200)))
    assert [(p["source"], p["text"]) for p in data["pages"]] == [
        ("file", "Invoice INV-1042, total 179.85"),
        ("model", "from the model"),
    ]
    assert len(fake.seen) == 1 and data["model"] == "glm-ocr"


async def test_no_model_is_named_or_called_for_a_text_pdf(admin, make_key, fake):
    headers, _ = await make_key("my-app")
    data = await ocr(admin, headers, pdf(LINE, LINE))
    assert data["model"] is None and data["complete"] and not fake.seen
    logs = await admin.get("/api/logs")
    assert [(r["source"], r["model"], r["status"]) for r in logs.json()] == [("my-app", "PDF text", "ok")]
    assert "INV-1042" not in logs.text


@pytest.mark.parametrize(
    "fields", [{"read_as_image": "true"}, {"prompt": "Total?"}, {"json_schema": '{"type": "object"}'}]
)
async def test_the_model_reads_when_asked_to(admin, make_key, fake, fields):
    headers, _ = await make_key()
    assert (await ocr(admin, headers, pdf(LINE), **fields))["pages"][0]["source"] == "model"
    assert fake.seen[0][1][0].images


async def test_an_admins_own_prompt_is_followed(admin, make_key, fake):
    headers, _ = await make_key()
    task = next(e for e in (await admin.get("/api/endpoints")).json() if e["task"] == "image_to_text")
    await admin.put("/api/endpoints/image_to_text", json=task | {"prompt": "Translate to English."})
    assert (await ocr(admin, headers, pdf(LINE)))["pages"][0]["source"] == "model"


async def test_the_console_can_choose(admin, fake):
    async def sources(**fields):
        response = await admin.post("/api/image-to-text", files={"file": ("a", pdf(LINE))}, data=fields)
        return [e["source"] for e in map(json.loads, response.text.splitlines()) if e["type"] == "page"]

    assert await sources() == ["file"]
    assert await sources(read_as_image="true") == ["model"]
