"""Translates between the OpenAI chat format and the gateway's own messages."""

import json
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import aclosing

from app.core.errors import AppError
from app.modules.endpoints import service
from app.modules.public.schemas import ChatIn, ChatMessage
from app.providers.base import ChatChunk, Message, ToolCall


def to_messages(items: list[ChatMessage]) -> list[Message]:
    names: dict[str, str] = {}  # Tool results refer to a call by id. Some engines want the tool's name.
    out = []
    for item in items:
        calls = []
        for call in item.tool_calls or []:
            try:
                arguments = json.loads(call.function.arguments or "{}")
            except ValueError:
                arguments = None
            if not isinstance(arguments, dict):
                raise AppError(422, "bad_tool_call", f"The arguments of tool call '{call.id}' are not a JSON object.")
            names[call.id] = call.function.name
            calls.append(ToolCall(call.function.name, arguments, call.id))
        if item.role == "tool" and item.tool_call_id not in names:
            raise AppError(422, "bad_tool_result", "A tool message must answer an earlier tool call.")
        role = "system" if item.role == "developer" else item.role
        tool_name = names[item.tool_call_id] if item.role == "tool" else None
        out.append(Message(role, item.text(), tool_calls=calls, tool_name=tool_name, tool_call_id=item.tool_call_id))
    return out


def to_tools(body: ChatIn) -> list[dict] | None:
    if not body.tools or body.tool_choice == "none":
        return None
    if body.tool_choice not in (None, "auto"):
        raise AppError(422, "tool_choice_unsupported", "Only 'auto' and 'none' are supported for tool_choice.")
    return [t.function.model_dump() for t in body.tools]


def to_format(body: ChatIn) -> dict | str | None:
    wanted = body.response_format
    if wanted is None or wanted.type == "text":
        return None
    if wanted.type == "json_object":
        return "json"
    if wanted.json_schema is None:
        raise AppError(422, "bad_response_format", "Add json_schema with a schema, or use the type 'json_object'.")
    return wanted.json_schema.schema_


def _calls_out(calls: list[ToolCall]) -> list[dict]:
    return [
        {
            "id": c.id or f"call_{uuid.uuid4().hex}",
            "type": "function",
            "function": {"name": c.name, "arguments": json.dumps(c.arguments, ensure_ascii=False)},
        }
        for c in calls
    ]


def _usage(chunk: ChatChunk) -> dict:
    return {
        "prompt_tokens": chunk.prompt_tokens,
        "completion_tokens": chunk.completion_tokens,
        "total_tokens": chunk.prompt_tokens + chunk.completion_tokens,
    }


def _finish_reason(truncated: bool, called: bool) -> str:
    return "length" if truncated else "tool_calls" if called else "stop"


def new_reply(model: str) -> dict:
    """The fields every part of one reply shares."""
    return {"id": f"chatcmpl-{uuid.uuid4().hex}", "created": int(time.time()), "model": model}


def completion(base: dict, result: ChatChunk) -> dict:
    message: dict = {"role": "assistant", "content": result.text}
    if result.thinking:
        message["reasoning_content"] = result.thinking
    if result.tool_calls:
        message |= {"content": result.text or None, "tool_calls": _calls_out(result.tool_calls)}
    finish = _finish_reason(result.truncated, bool(result.tool_calls))
    return base | {
        "object": "chat.completion",
        "choices": [{"index": 0, "message": message, "finish_reason": finish}],
        "usage": _usage(result),
    }


async def stream_completion(
    target: service.Target,
    messages: list[Message],
    tools: list[dict] | None,
    source: str,
    base: dict,
    with_usage: bool,
) -> AsyncIterator[str]:
    def line(data: dict) -> str:
        return f"data: {json.dumps(data)}\n\n"

    def event(delta: dict, finish: str | None = None) -> str:
        choice = {"index": 0, "delta": delta, "finish_reason": finish}
        return line(base | {"object": "chat.completion.chunk", "choices": [choice]})

    called = 0
    yield event({"role": "assistant", "content": ""})
    try:
        async with aclosing(service.stream_chat(target, messages, source, tools)) as chunks:
            async for chunk in chunks:
                if chunk.thinking:
                    yield event({"reasoning_content": chunk.thinking})
                if chunk.text:
                    yield event({"content": chunk.text})
                if chunk.tool_calls:
                    calls = enumerate(_calls_out(chunk.tool_calls), start=called)
                    yield event({"tool_calls": [{"index": i} | c for i, c in calls]})
                    called += len(chunk.tool_calls)
                if chunk.done:
                    yield event({}, _finish_reason(chunk.truncated, called > 0))
                    if with_usage:
                        yield line(base | {"object": "chat.completion.chunk", "choices": [], "usage": _usage(chunk)})
    except AppError as exc:
        yield line({"error": {"code": exc.code, "message": exc.message}})
        return
    yield "data: [DONE]\n\n"
