from datetime import datetime

from pydantic import BaseModel, Field

from app.core.schemas import Id, Out


class AgentIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    instructions: str = Field(min_length=1, max_length=20_000)
    model_id: Id
    tools: list[str] = Field(default_factory=list, max_length=20)
    max_steps: int = Field(10, ge=1, le=100)
    timeout_s: int = Field(600, ge=10, le=7200)
    enabled: bool = True


class AgentOut(Out, AgentIn):
    id: int


class RunIn(BaseModel):
    input: str = Field(min_length=1, max_length=100_000)


class StepOut(Out):
    position: int
    type: str
    content: dict
    created_at: datetime


class RunOut(Out):
    id: int
    agent_id: int
    status: str
    input: str
    output: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class RunDetail(RunOut):
    steps: list[StepOut]
