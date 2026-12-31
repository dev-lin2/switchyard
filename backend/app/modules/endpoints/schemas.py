from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.core.schemas import Id, Out

Task = Literal["chat", "coding", "image_to_text"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class ProviderIn(BaseModel):
    name: Name
    type: str = "ollama"
    base_url: str = Field(max_length=500, pattern=r"^https?://[^\s/]+")
    api_key: str | None = Field(None, max_length=1000, description="Leave out to keep the current key.")
    enabled: bool = True


class ProviderOut(Out):
    id: int
    name: str
    type: str
    base_url: str
    has_api_key: bool
    enabled: bool


class ModelIn(BaseModel):
    provider_id: Id
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    num_ctx: int = Field(8192, ge=512, le=1_000_000)
    num_predict: int = Field(2048, ge=1, le=100_000)
    temperature: float | None = Field(None, ge=0, le=2)
    keep_alive: str = Field("5m", pattern=r"^(-1|0|\d+(s|m|h))$")
    timeout_s: int = Field(120, ge=5, le=3600)
    max_concurrent: int = Field(1, ge=1, le=64)
    enabled: bool = True


class ModelOut(Out, ModelIn):
    id: int


class EndpointIn(BaseModel):
    model_id: Id | None
    prompt: str = Field("", max_length=20_000)
    enabled: bool = True


class EndpointOut(Out, EndpointIn):
    task: Task


class RequestLogOut(Out):
    id: int
    created_at: datetime
    source: str
    task: str
    model: str
    status: str
    duration_ms: int
    prompt_tokens: int
    completion_tokens: int


LogResult = Literal["ok", "cancelled", "problem"]


class LogFilters(BaseModel):
    sources: list[str]
    models: list[str]
