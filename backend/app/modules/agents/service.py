from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import now
from app.core.errors import AppError, not_found
from app.modules.agents.models import Agent, Run, RunStep
from app.modules.agents.schemas import RunDetail, RunOut, StepOut


async def start_run(db: AsyncSession, agent_id: int, text: str, api_key_id: int | None = None) -> Run:
    agent = await db.get(Agent, agent_id)
    if agent is None:
        raise not_found("Agent")
    if not agent.enabled:
        raise AppError(409, "agent_disabled", "This agent is turned off.")
    run = Run(agent_id=agent_id, input=text, api_key_id=api_key_id)
    db.add(run)
    await db.commit()
    return run


async def get_run(db: AsyncSession, run_id: int, api_key_id: int | None = None) -> Run:
    """An app can only see the runs it started. Pass no key for signed-in users."""
    run = await db.get(Run, run_id)
    if run is None or (api_key_id is not None and run.api_key_id != api_key_id):
        raise not_found("Run")
    return run


async def run_detail(db: AsyncSession, run: Run) -> RunDetail:
    steps = await db.scalars(select(RunStep).where(RunStep.run_id == run.id).order_by(RunStep.position))
    return RunDetail(**RunOut.model_validate(run).model_dump(), steps=[StepOut.model_validate(s) for s in steps])


async def cancel_run(db: AsyncSession, run: Run) -> Run:
    # Conditional updates, because a worker may change the status at the same moment.
    await db.execute(
        update(Run).where(Run.id == run.id, Run.status == "queued").values(status="cancelled", finished_at=now())
    )
    await db.execute(update(Run).where(Run.id == run.id, Run.status == "running").values(status="cancelling"))
    await db.commit()
    await db.refresh(run)
    return run
