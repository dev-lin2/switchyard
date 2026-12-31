"""The contract every model engine implements. Add a new engine by subclassing Provider."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from app.core.errors import AppError


class ProviderError(AppError):
    def __init__(self, message: str, code: str = "provider_error", status: int = 502):
        super().__init__(status, code, message)


@dataclass
class ModelCall:
    model: str
    num_ctx: int
    num_predict: int
    temperature: float | None
    keep_alive: str
    timeout_s: int
    format: dict | str | None = None  # A JSON schema the answer must follow, or "json" for any JSON.


@dataclass
class ToolCall:
    name: str
    arguments: dict
    id: str = ""  # Empty when the engine does not give one.


@dataclass
class Message:
    role: str  # system | user | assistant | tool
    content: str = ""
    images: list[str] = field(default_factory=list)  # Raw base64, no data: prefix.
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_name: str | None = None
    tool_call_id: str | None = None  # Which call a tool message answers.


@dataclass
class ChatChunk:
    text: str = ""
    thinking: str = ""  # Reasoning shown before the answer. Not part of it.
    tool_calls: list[ToolCall] = field(default_factory=list)
    done: bool = False
    truncated: bool = False  # True when the model hit its output limit.
    prompt_tokens: int = 0
    completion_tokens: int = 0


class Provider(ABC):
    def __init__(self, base_url: str, api_key: str | None = None):
        self.base_url, self.api_key = base_url.rstrip("/"), api_key

    @abstractmethod
    def stream(
        self, call: ModelCall, messages: list[Message], tools: list[dict] | None = None
    ) -> AsyncIterator[ChatChunk]: ...

    @abstractmethod
    async def list_models(self) -> list[str]: ...

    async def loaded_models(self) -> list[dict]:
        """Models in memory now: [{name, size_bytes, gpu_bytes}]. Optional."""
        return []

    async def chat(self, call: ModelCall, messages: list[Message], tools: list[dict] | None = None) -> ChatChunk:
        result = ChatChunk()
        async for chunk in self.stream(call, messages, tools):
            result.text += chunk.text
            result.tool_calls += chunk.tool_calls
            if chunk.done:
                result.done, result.truncated = True, chunk.truncated
                result.prompt_tokens, result.completion_tokens = chunk.prompt_tokens, chunk.completion_tokens
        if not result.done:
            raise ProviderError("The model server closed the connection before finishing.")
        return result
