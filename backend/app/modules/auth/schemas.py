from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.core.schemas import Id, Out

Email = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
]
Password = Annotated[str, Field(min_length=12, max_length=200)]
Role = Literal["admin", "viewer"]
Scope = Literal["chat", "coding", "image_to_text", "agents"]


class LoginIn(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class UserOut(Out):
    id: int
    email: str
    role: Role
    is_active: bool
    created_at: datetime


class UserIn(BaseModel):
    email: Email
    password: Password
    role: Role = "viewer"


class UserPatch(BaseModel):
    role: Role | None = None
    is_active: bool | None = None
    password: Password | None = None


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    scopes: list[Scope] = Field(default_factory=list)
    model_ids: list[Id] = Field(default_factory=list, max_length=200, description="Models it may call by name.")
    rate_limit_per_minute: int = Field(60, ge=1, le=10_000)

    @model_validator(mode="after")
    def allows_something(self):
        if not self.scopes and not self.model_ids:
            raise ValueError("Choose at least one task or model.")
        return self


class ApiKeyOut(Out):
    id: int
    name: str
    prefix: str
    scopes: list[Scope]
    model_ids: list[int]
    rate_limit_per_minute: int
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str  # Shown once.
