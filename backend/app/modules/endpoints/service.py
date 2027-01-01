"""Every model call in the project goes through here: limits, errors and logs live in one place."""

import asyncio
import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionLocal
from app.core.errors import AppError
from app.modules.endpoints.documents import Page, load_pages
from app.modules.endpoints.models import Endpoint, Model, RequestLog
from app.modules.settings.service import get_runtime_settings
from app.providers.base import ChatChunk, Message, ModelCall, Provider
from app.providers.registry import build_provider

PDF_TEXT = "PDF text"  # Shown as the model in the logs when a file holds its own text.


@dataclass
class Target:
    """A model that is ready to call, detached from the database session."""

    model_id: int
    task: str
    prompt: str
    max_concurrent: int
    call: ModelCall
    provider: Provider


def build_target(model: Model | None, task: str, prompt: str = "") -> Target:
    if model is None or not model.available:
        raise AppError(503, "not_configured", f"No enabled model is set for '{task}'. Ask an admin to set one.")
    provider = build_provider(model.provider.type, model.provider.base_url, model.provider.api_key_encrypted)
    call = ModelCall(model.name, model.num_ctx, model.num_predict, model.temperature, model.keep_alive, model.timeout_s)
    return Target(model.id, task, prompt, model.max_concurrent, call, provider)


async def resolve(db: AsyncSession, task: str) -> Target:
    endpoint = await db.get(Endpoint, task)
    if endpoint is None or not endpoint.enabled:
        raise AppError(503, "endpoint_disabled", f"The '{task}' endpoint is turned off.")
    model = await db.get(Model, endpoint.model_id) if endpoint.model_id else None
    target = build_target(model, task, endpoint.prompt)
    await db.commit()  # Give the connection back before a slow model call.
    return target


async def resolve_direct(db: AsyncSession, model: Model) -> Target:
    """For apps that name a model. No task prompt is added. The caller checks that the app may use it."""
    target = build_target(model, "direct")
    await db.commit()  # Give the connection back before a slow model call.
    return target


async def resolve_model(db: AsyncSession, model_id: int) -> Target:
    """For the chat page, where the person picks the model. The chat task's prompt and on/off switch still apply."""
    endpoint = await db.get(Endpoint, "chat")
    if endpoint is None or not endpoint.enabled:
        raise AppError(503, "endpoint_disabled", "Chat is turned off. Ask an admin to turn it on.")
    model = await db.get(Model, model_id)
    if model is None or not model.available:
        raise AppError(422, "model_unavailable", "That model is no longer available. Pick another one.")
    return build_target(model, "chat", endpoint.prompt)


_slots: dict[tuple[int, int], asyncio.Semaphore] = {}


@asynccontextmanager
async def _slot(target: Target):
    """Limits parallel calls per model, in this process. The API and each worker count separately."""
    slot = _slots.setdefault((target.model_id, target.max_concurrent), asyncio.Semaphore(target.max_concurrent))
    try:
        async with asyncio.timeout(target.call.timeout_s):
            await slot.acquire()
    except TimeoutError as exc:
        raise AppError(503, "model_busy", "The model is busy. Try again shortly.") from exc
    try:
        yield
    finally:
        slot.release()


async def stream_chat(
    target: Target, messages: list[Message], source: str, tools: list[dict] | None = None
) -> AsyncIterator[ChatChunk]:
    started, status, usage = time.monotonic(), "cancelled", ChatChunk()
    try:
        async with _slot(target):
            async for chunk in target.provider.stream(target.call, messages, tools):
                if chunk.done:
                    usage, status = chunk, "truncated" if chunk.truncated else "ok"
                yield chunk
        if status == "cancelled":
            raise AppError(502, "provider_error", "The model server closed the connection before finishing.")
    except AppError as exc:
        status = exc.code
        raise
    except Exception:
        status = "internal_error"
        raise
    finally:
        log = RequestLog(
            source=source,
            task=target.task,
            model=target.call.model,
            status=status,
            duration_ms=int((time.monotonic() - started) * 1000),
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
        )
        await asyncio.shield(_save(log))  # Still logged when the caller disconnects.


async def _save(log: RequestLog) -> None:
    async with SessionLocal() as db:
        db.add(log)
        await db.commit()


async def chat(target: Target, messages: list[Message], source: str, tools: list[dict] | None = None) -> ChatChunk:
    result = ChatChunk()
    async for chunk in stream_chat(target, messages, source, tools):
        result.text += chunk.text
        result.thinking += chunk.thinking
        result.tool_calls += chunk.tool_calls
        if chunk.done:
            result.done, result.truncated = True, chunk.truncated
            result.prompt_tokens, result.completion_tokens = chunk.prompt_tokens, chunk.completion_tokens
    return result


def with_system_prompt(target: Target, messages: list[Message]) -> list[Message]:
    return [Message("system", target.prompt), *messages] if target.prompt else messages


OCR_PROMPT = "Text Recognition:"  # Also what the image_to_text task starts with.


async def prepare_pages(
    db: AsyncSession, data: bytes, source: str, read_as_image: bool = False
) -> tuple[Target, list[Page]]:
    """Checks the file and splits it into pages. Call read_page() for each one."""
    started = time.monotonic()
    settings = await get_runtime_settings(db)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise AppError(413, "file_too_large", f"The file is larger than {settings.max_upload_mb} MB.")
    target = await resolve(db, "image_to_text")
    # Another prompt asks for more than the plain text, so only the model can follow it.
    use_text = not read_as_image and target.prompt in ("", OCR_PROMPT)
    pages = await load_pages(data, settings.max_pdf_pages, settings.image_max_side, use_text)
    if any(p.text is not None for p in pages):  # No model is called for these, so they are logged here.
        duration = int((time.monotonic() - started) * 1000)
        await _save(RequestLog(source=source, task=target.task, model=PDF_TEXT, status="ok", duration_ms=duration))
    return target, pages


async def read_page(target: Target, content: Page, number: int, source: str) -> dict:
    if content.text is not None:
        return {"page": number, "text": content.text, "complete": True, "source": "file"}
    result = await chat(target, [Message("user", target.prompt or OCR_PROMPT, [content.image])], source)
    page = {"page": number, "text": result.text, "complete": not result.truncated, "source": "model"}
    return page | {"data": _read_json(result.text)} if target.call.format else page


def _not_a_number(_: str):
    raise ValueError("JSON has no NaN or Infinity.")


def _read_json(text: str):
    """The model's answer as data, or None when it is not valid JSON that can be sent on."""
    try:
        data = json.loads(text, parse_constant=_not_a_number)
        json.dumps(data, ensure_ascii=False).encode()  # Fails on half characters, which cannot be sent.
        return data
    except (ValueError, RecursionError):
        return None


def _schema_from(text: str) -> dict:
    try:
        schema = json.loads(text, parse_constant=_not_a_number)
    except (ValueError, RecursionError):
        schema = None
    if not isinstance(schema, dict) or not schema:
        raise AppError(422, "bad_json_schema", 'json_schema must be a JSON Schema object, such as {"type": "object"}.')
    return schema


async def image_to_text(
    db: AsyncSession,
    data: bytes,
    source: str,
    prompt: str | None = None,
    json_schema: str | None = None,
    read_as_image: bool = False,
) -> dict:
    """prompt replaces the admin's prompt for this file. json_schema makes each page's answer follow that shape."""
    schema = _schema_from(json_schema) if json_schema else None
    target, contents = await prepare_pages(db, data, source, read_as_image or bool(prompt or schema))
    target.prompt = prompt or target.prompt
    if schema:
        # The engine enforces the shape but does not show it to the model, so the prompt has to.
        ask = prompt or "Extract the information in this document."
        target.prompt = f"{ask}\n\nReply with JSON that follows this schema:\n{json.dumps(schema, ensure_ascii=False)}"
        target.call.format = schema
    pages = [await read_page(target, content, number, source) for number, content in enumerate(contents, start=1)]
    return {
        "text": "\n\n".join(p["text"] for p in pages),
        "complete": all(p["complete"] for p in pages),
        "pages": pages,
        "model": target.call.model if any(p["source"] == "model" for p in pages) else None,
    }
