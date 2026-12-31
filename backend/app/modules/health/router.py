import asyncio
import secrets
from datetime import timedelta

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

from app.core.config import get_config
from app.core.db import now
from app.core.errors import AppError
from app.modules.agents.models import Run
from app.modules.auth.deps import CurrentUser, Db
from app.modules.endpoints.models import Provider, RequestLog
from app.modules.settings.service import get_value, put_value
from app.providers.registry import build_provider

router = APIRouter(tags=["health"])


@router.get("/health")
async def liveness(db: Db):
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}


class HostMetrics(BaseModel):
    """Sent by scripts/host_metrics.py, because a container cannot see the Mac's own RAM and disk."""

    hostname: str = Field(max_length=200)
    cpu_percent: float
    ram_used_bytes: int
    ram_total_bytes: int
    disk_used_bytes: int
    disk_total_bytes: int


@router.post("/api/host-metrics", status_code=204)
async def receive_host_metrics(body: HostMetrics, request: Request, db: Db):
    expected = get_config().host_metrics_token
    given = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not expected or not secrets.compare_digest(given.encode(), expected.encode()):
        raise AppError(401, "invalid_token", "The host metrics token is wrong.")
    await put_value(db, "host_metrics", body.model_dump())


async def _provider_status(row: Provider) -> dict:
    out = {
        "id": row.id,
        "name": row.name,
        "type": row.type,
        "reachable": False,
        "error": None,
        "loaded_models": [],
    }
    try:
        provider = build_provider(row.type, row.base_url, row.api_key_encrypted)
        out |= {"loaded_models": await provider.loaded_models(), "reachable": True}
    except AppError as exc:
        out["error"] = exc.message
    except Exception:
        out["error"] = "The check failed."
    return out


@router.get("/api/health/overview")
async def overview(_: CurrentUser, db: Db):
    providers = (await db.scalars(select(Provider).where(Provider.enabled).order_by(Provider.name))).all()
    host = await get_value(db, "host_metrics")
    runs = dict((await db.execute(select(Run.status, func.count()).group_by(Run.status))).all())
    since = now() - timedelta(hours=24)
    totals = (
        await db.execute(
            select(
                func.count(),
                func.count().filter(RequestLog.status.not_in(("ok", "cancelled"))),
                func.avg(RequestLog.duration_ms),
            ).where(RequestLog.created_at > since)
        )
    ).one()
    db_bytes = None
    if db.bind.dialect.name == "postgresql":
        db_bytes = await db.scalar(text("SELECT pg_database_size(current_database())"))
    await db.commit()
    return {
        "host": host.value if host else None,
        "host_updated_at": host.updated_at if host else None,
        "host_stale": host is None or now() - host.updated_at > timedelta(seconds=90),
        "providers": await asyncio.gather(*(_provider_status(p) for p in providers)),
        "runs": {
            "queued": runs.get("queued", 0),
            "running": runs.get("running", 0) + runs.get("cancelling", 0),
        },
        "requests_24h": {"total": totals[0], "problems": totals[1], "avg_ms": int(totals[2] or 0)},
        "database_bytes": db_bytes,
    }
