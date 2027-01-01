"""Request and response formats of /v1. Chat follows the OpenAI API."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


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


class JsonSchema(BaseModel):
    name: str = "answer"
    schema_: dict = Field(alias="schema", min_length=1)


class ResponseFormat(BaseModel):
    type: Literal["text", "json_object", "json_schema"]
    json_schema: JsonSchema | None = Field(None, description="Required when type is 'json_schema'.")


class ChatIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "model": "chat",
                "messages": [
                    {"role": "system", "content": "Answer in one short sentence."},
                    {"role": "user", "content": "What is an accrual?"},
                ],
            }
        }
    )

    messages: list[ChatMessage] = Field(min_length=1, max_length=5000)
    model: str | None = Field(
        None, max_length=300, description="An id from GET /v1/models: a task such as 'coding', or a model name."
    )
    stream: bool = False
    stream_options: StreamOptions | None = None
    temperature: float | None = Field(None, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=1, description="Can lower the configured limit, never raise it.")
    max_completion_tokens: int | None = Field(None, ge=1, description="Newer name for max_tokens.")
    response_format: ResponseFormat | None = Field(
        None, description="Makes the answer JSON. Also say in a message what each field should hold."
    )
    tools: list[ToolDef] | None = Field(
        None, max_length=256, description="The calling app runs these, not the gateway."
    )
    tool_choice: str | dict | None = Field(None, description="'auto' or 'none'.")


class ToolCallOut(BaseModel):
    id: str
    type: Literal["function"]
    function: FunctionCall


class AnswerOut(BaseModel):
    role: Literal["assistant"]
    content: str | None
    reasoning_content: str | None = Field(None, description="The model's thinking, if it shares any.")
    tool_calls: list[ToolCallOut] | None = None


class ChoiceOut(BaseModel):
    index: int
    message: AnswerOut
    finish_reason: Literal["stop", "length", "tool_calls"] = Field(description="'length' means it was cut short.")


class UsageOut(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatOut(BaseModel):
    """Describes openai.completion() for the API reference."""

    id: str
    object: Literal["chat.completion"]
    created: int
    model: str = Field(description="The model that answered.")
    choices: list[ChoiceOut]
    usage: UsageOut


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
    source: Literal["file", "model"] = Field(description="'file' when the PDF already contained this text.")
    data: Any = Field(None, description="The page as JSON, when you sent json_schema. Null if it was not valid JSON.")


class OcrOut(BaseModel):
    text: str
    complete: bool = Field(description="False when the model hit its output limit and text may be missing.")
    pages: list[OcrPage]
    model: str | None = Field(description="Null when no page needed a model.")


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorOut(BaseModel):
    error: ErrorDetail


class InvalidOut(BaseModel):
    """A field is missing or has the wrong type."""

    detail: list[dict]
