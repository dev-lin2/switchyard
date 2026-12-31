"""Runs agents from the queue. Start more workers with: docker compose up -d --scale worker=3"""

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import delete, select, update

from app import models  # noqa: F401  Loads every table.
from app.core.config import get_config
from app.core.db import SessionLocal, engine, now
from app.core.errors import AppError
from app.modules.agents.models import Agent, Run, RunStep
from app.modules.auth.models import Session
from app.modules.chat.models import Conversation
from app.modules.endpoints.models import Model, RequestLog
from app.modules.endpoints.service import build_target
from app.modules.settings.service import get_runtime_settings
from app.runtime.loop import run_agent

log = logging.getLogger("worker")
POLL_S, STALE_AFTER = 1.0, timedelta(seconds=60)
FINISHED = ("succeeded", "failed", "cancelled")


async def claim_run() -> int | None:
    """SKIP LOCKED lets several workers share the queue without taking the same run."""
    async with SessionLocal() as db:
        run = await db.scalar(
            select(Run).where(Run.status == "queued").order_by(Run.id).limit(1).with_for_update(skip_locked=True)
        )
        if run is None:
            return None
        run.status, run.started_at, run.heartbeat_at = "running", now(), now()
        await db.commit()
        return run.id


async def _execute(run_id: int) -> str:
    async with SessionLocal() as db:
        run = await db.get(Run, run_id)
        agent = await db.get(Agent, run.agent_id)
        target = build_target(await db.get(Model, agent.model_id), "agent")
    position = 0

    async def save_step(type_: str, content: dict) -> None:
        nonlocal position
        position += 1
        async with SessionLocal() as db:
            db.add(RunStep(run_id=run_id, position=position, type=type_, content=content))
            await db.commit()

    try:
        async with asyncio.timeout(agent.timeout_s):
            return await run_agent(
                target, agent.instructions, agent.tools, agent.max_steps, run.input, run_id, save_step
            )
    except TimeoutError as exc:
        raise AppError(504, "run_timeout", f"The run took longer than {agent.timeout_s} seconds.") from exc


async def process_run(run_id: int) -> None:
    task = asyncio.create_task(_execute(run_id))
    result = {"status": "failed", "output": None, "error": None}
    try:
        while not task.done():
            await asyncio.wait({task}, timeout=2)
            async with SessionLocal() as db:
                await db.execute(update(Run).where(Run.id == run_id).values(heartbeat_at=now()))
                await db.commit()
                if await db.scalar(select(Run.status).where(Run.id == run_id)) == "cancelling":
                    task.cancel()
        result |= {"status": "succeeded", "output": task.result()}
    except asyncio.CancelledError:
        if not task.done():  # The worker itself is stopping.
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            result["error"] = "The worker was stopped."
            await asyncio.shield(_finish(run_id, result))
            raise
        result["status"] = "cancelled"
    except AppError as exc:
        result["error"] = exc.message
    except Exception:
        log.exception("run=%s crashed", run_id)
        result["error"] = "Internal error. See the worker log."
    await _finish(run_id, result)


async def _finish(run_id: int, result: dict) -> None:
    async with SessionLocal() as db:
        await db.execute(update(Run).where(Run.id == run_id).values(**result, finished_at=now()))
        await db.commit()


async def housekeeping() -> None:
    async with SessionLocal() as db:
        # A worker that died without cleaning up. Not retried, since tools may already have acted.
        await db.execute(
            update(Run)
            .where(Run.status.in_(("running", "cancelling")), Run.heartbeat_at < now() - STALE_AFTER)
            .values(status="failed", error="The worker stopped during this run.", finished_at=now())
        )
        settings = await get_runtime_settings(db)
        cutoff = now() - timedelta(days=settings.log_retention_days)
        await db.execute(delete(RequestLog).where(RequestLog.created_at < cutoff))
        await db.execute(delete(Run).where(Run.status.in_(FINISHED), Run.finished_at < cutoff))
        chat_cutoff = now() - timedelta(days=settings.chat_retention_days)
        await db.execute(delete(Conversation).where(Conversation.updated_at < chat_cutoff))
        await db.execute(delete(Session).where(Session.expires_at < now()))
        await db.commit()


async def _consumer() -> None:
    while True:
        try:
            run_id = await claim_run()
            if run_id is not None:
                await process_run(run_id)
                continue
        except Exception:
            log.exception("Worker error, retrying")
        await asyncio.sleep(POLL_S)


async def _housekeeper() -> None:
    while True:
        try:
            await housekeeping()
        except Exception:
            log.exception("Housekeeping failed")
        await asyncio.sleep(60)


async def main() -> None:
    log.info("Worker started")
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(_housekeeper())
            for _ in range(get_config().worker_concurrency):
                group.create_task(_consumer())
    finally:
        await engine.dispose()


def _run() -> None:
    import signal

    async def runner():
        task = asyncio.current_task()
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
        await main()

    try:
        asyncio.run(runner())
    except (asyncio.CancelledError, KeyboardInterrupt):
        log.info("Worker stopped")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    _run()
