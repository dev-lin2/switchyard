from fastapi import APIRouter
from sqlalchemy import select

import app.tools  # noqa: F401  Registers all tools.
from app.core.errors import AppError, not_found
from app.core.schemas import Id
from app.modules.agents import service
from app.modules.agents.models import Agent, Run
from app.modules.agents.schemas import AgentIn, AgentOut, RunDetail, RunIn, RunOut
from app.modules.auth.deps import Admin, CurrentUser, Db
from app.modules.endpoints.models import Model
from app.tools.registry import TOOLS

router = APIRouter(prefix="/api", tags=["agents"])


@router.get("/tools")
async def list_tools(_: CurrentUser):
    return [{"name": t.name, "description": t.description, "risk": t.risk} for t in TOOLS.values()]


async def _validate(db, body: AgentIn) -> None:
    unknown = [name for name in body.tools if name not in TOOLS]
    if unknown:
        raise AppError(422, "unknown_tool", f"Unknown tools: {', '.join(unknown)}")
    if await db.get(Model, body.model_id) is None:
        raise not_found("Model")


@router.get("/agents", response_model=list[AgentOut])
async def list_agents(_: CurrentUser, db: Db):
    return (await db.scalars(select(Agent).order_by(Agent.name))).all()


@router.post("/agents", response_model=AgentOut, status_code=201)
async def create_agent(body: AgentIn, _: Admin, db: Db):
    await _validate(db, body)
    agent = Agent(**body.model_dump())
    db.add(agent)
    await db.commit()
    return agent


@router.put("/agents/{agent_id}", response_model=AgentOut)
async def update_agent(agent_id: Id, body: AgentIn, _: Admin, db: Db):
    agent = await db.get(Agent, agent_id)
    if agent is None:
        raise not_found("Agent")
    await _validate(db, body)
    for key, value in body.model_dump().items():
        setattr(agent, key, value)
    await db.commit()
    return agent


@router.get("/runs", response_model=list[RunOut])
async def list_runs(_: CurrentUser, db: Db, agent_id: Id | None = None):
    query = select(Run).order_by(Run.id.desc()).limit(50)
    if agent_id:
        query = query.where(Run.agent_id == agent_id)
    return (await db.scalars(query)).all()


@router.post("/agents/{agent_id}/runs", response_model=RunOut, status_code=202)
async def start_run(agent_id: Id, body: RunIn, _: Admin, db: Db):
    return await service.start_run(db, agent_id, body.input)


@router.get("/runs/{run_id}", response_model=RunDetail)
async def read_run(run_id: Id, _: CurrentUser, db: Db):
    return await service.run_detail(db, await service.get_run(db, run_id))


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
async def cancel_run(run_id: Id, _: Admin, db: Db):
    return await service.cancel_run(db, await service.get_run(db, run_id))
