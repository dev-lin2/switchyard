"""Request and response formats of /v1. Chat follows the OpenAI API."""

from typing import Literal

from pydantic import BaseModel, Field


class TextPart(BaseModel):
    type: Literal["text"]
    text: str


class FunctionCall(BaseModel):
    name: str
    arguments: str = "{}"  # JSON as text, as OpenAI does.


class ToolCallIn(BaseModel):
    id: str
    function: FunctionCall


class ChatMessage(BaseModel):
    role: Literal["system", "developer", "user", "assistant", "tool"]
    content: str | list[TextPart] | None = None
    tool_calls: list[ToolCallIn] | None = None
    tool_call_id: str | None = None

    def text(self) -> str:
        if isinstance(self.content, list):
            return "".join(p.text for p in self.content)
        return self.content or ""


class FunctionDef(BaseModel):
    name: str
    description: str = ""
    parameters: dict = Field(default_factory=lambda: {"type": "object", "properties": {}})


class ToolDef(BaseModel):
    type: Literal["function"]
    function: FunctionDef


class StreamOptions(BaseModel):
    include_usage: bool = False


class ChatIn(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=5000)
    model: str | None = Field(
        None, max_length=300, description="An id from GET /v1/models: a task such as 'coding', or a model name."
    )
    stream: bool = False
    stream_options: StreamOptions | None = None
    temperature: float | None = Field(None, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=1, description="Can lower the configured limit, never raise it.")
    max_completion_tokens: int | None = Field(None, ge=1, description="Newer name for max_tokens.")
    tools: list[ToolDef] | None = Field(
        None, max_length=256, description="The calling app runs these, not the gateway."
    )
    tool_choice: str | dict | None = Field(None, description="'auto' or 'none'.")


class ModelOut(BaseModel):
    id: str = Field(description="Put this in 'model'.")
    object: Literal["model"] = "model"
    created: int = 0
    owned_by: str = "switchyard"
    type: Literal["task", "model"] = Field(description="A task's model is chosen by an admin and may change.")
    context_length: int
    max_output_tokens: int


class ModelList(BaseModel):
    object: Literal["list"] = "list"
    data: list[ModelOut]


class OcrPage(BaseModel):
    page: int
    text: str
    complete: bool


class OcrOut(BaseModel):
    text: str
    complete: bool = Field(description="False when the model hit its output limit and text may be missing.")
    pages: list[OcrPage]
    model: str
