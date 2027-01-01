import json
import ssl
from collections.abc import AsyncIterator
from functools import lru_cache

import httpx

from app.providers.base import ChatChunk, Message, ModelCall, Provider, ProviderError, ToolCall


@lru_cache
def _certificates() -> ssl.SSLContext:
    """Loaded once. On Windows this takes about a second, and nothing else can run meanwhile."""
    return httpx.create_ssl_context(trust_env=False)


def _keep_alive(value: str) -> str | int:
    """Ollama wants -1 and 0 as numbers, and durations such as 5m as text."""
    try:
        return int(value)
    except ValueError:
        return value


def _message(m: Message) -> dict:
    out: dict = {"role": m.role, "content": m.content}
    if m.images:
        out["images"] = m.images
    if m.tool_calls:
        out["tool_calls"] = [{"function": {"name": t.name, "arguments": t.arguments}} for t in m.tool_calls]
    if m.tool_name:
        out["tool_name"] = m.tool_name
    return out


class OllamaProvider(Provider):
    def _client(self, timeout: float) -> httpx.AsyncClient:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        return httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=httpx.Timeout(timeout, connect=5),
            trust_env=False,
            verify=_certificates(),
        )

    async def _get(self, path: str) -> dict:
        try:
            async with self._client(5) as client:
                response = await client.get(path)
                response.raise_for_status()
                return response.json()
        except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
            raise ProviderError(f"Cannot reach Ollama at {self.base_url}.", "provider_unreachable") from exc

    async def list_models(self) -> list[str]:
        return sorted(m["name"] for m in (await self._get("/api/tags")).get("models", []))

    async def loaded_models(self) -> list[dict]:
        return [
            {"name": m["name"], "size_bytes": m.get("size", 0), "gpu_bytes": m.get("size_vram", 0)}
            for m in (await self._get("/api/ps")).get("models", [])
        ]

    async def stream(
        self, call: ModelCall, messages: list[Message], tools: list[dict] | None = None
    ) -> AsyncIterator[ChatChunk]:
        options = {"num_ctx": call.num_ctx, "num_predict": call.num_predict}
        if call.temperature is not None:
            options["temperature"] = call.temperature
        body = {
            "model": call.model,
            "messages": [_message(m) for m in messages],
            "options": options,
            "keep_alive": _keep_alive(call.keep_alive),
            "stream": True,
        }
        if call.format:
            body["format"] = call.format
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        try:
            async with self._client(call.timeout_s) as client:
                async with client.stream("POST", "/api/chat", json=body) as response:
                    if response.status_code >= 400:
                        raw = await response.aread()
                        raise ProviderError(f"Ollama refused the request: {_error_text(raw)}")
                    async for line in response.aiter_lines():
                        if line.strip():
                            yield _chunk(json.loads(line))
        except httpx.TimeoutException as exc:
            raise ProviderError("The model took too long to answer.", "model_timeout", 504) from exc
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            raise ProviderError(f"Cannot reach Ollama at {self.base_url}.", "provider_unreachable") from exc
        except json.JSONDecodeError as exc:
            raise ProviderError("Ollama sent a reply that could not be read.") from exc


def _error_text(raw: bytes) -> str:
    try:
        return str(json.loads(raw)["error"])[:300]
    except (ValueError, KeyError, TypeError):
        return "unknown error"


def _chunk(data: dict) -> ChatChunk:
    if "error" in data:
        raise ProviderError(f"Ollama stopped with an error: {str(data['error'])[:300]}")
    message = data.get("message") or {}
    calls = [
        ToolCall(c["function"]["name"], c["function"].get("arguments") or {}, c.get("id") or "")
        for c in message.get("tool_calls") or []
    ]
    return ChatChunk(
        text=message.get("content") or "",
        thinking=message.get("thinking") or "",
        tool_calls=calls,
        done=bool(data.get("done")),
        truncated=data.get("done_reason") == "length",
        prompt_tokens=data.get("prompt_eval_count") or 0,
        completion_tokens=data.get("eval_count") or 0,
    )
