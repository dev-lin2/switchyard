"""Admin API: providers, models, task routing and request logs."""

from fastapi import APIRouter
from sqlalchemy import select

from app.core.errors import AppError, not_found
from app.core.schemas import Id
from app.core.security import encrypt
from app.modules.auth.deps import Admin, CurrentUser, Db
from app.modules.endpoints.models import IS_PROBLEM, Endpoint, Model, Provider, RequestLog
from app.modules.endpoints.schemas import (
    EndpointIn,
    EndpointOut,
    LogFilters,
    LogResult,
    ModelIn,
    ModelOut,
    ProviderIn,
    ProviderOut,
    RequestLogOut,
    Task,
)
from app.providers.registry import PROVIDERS, build_provider

router = APIRouter(prefix="/api", tags=["endpoints"])


async def _get(db, table, id_: int, label: str):
    row = await db.get(table, id_)
    if row is None:
        raise not_found(label)
    return row


async def _delete(db, row) -> None:
    await db.delete(row)
    await db.commit()


# Providers


@router.get("/provider-types", response_model=list[str])
async def provider_types(_: CurrentUser):
    return list(PROVIDERS)


@router.get("/providers", response_model=list[ProviderOut])
async def list_providers(_: CurrentUser, db: Db):
    return (await db.scalars(select(Provider).order_by(Provider.name))).all()


def _apply_provider(row: Provider, body: ProviderIn) -> None:
    if body.type not in PROVIDERS:
        raise AppError(422, "unknown_provider", f"Provider type '{body.type}' is not supported.")
    # A saved key must not be sent to a new address without being entered again.
    if row.has_api_key and row.base_url != body.base_url and body.api_key is None:
        raise AppError(422, "api_key_required", "Enter the API key again when you change the URL.")
    row.name, row.type, row.base_url, row.enabled = body.name, body.type, body.base_url, body.enabled
    if body.api_key is not None:
        row.api_key_encrypted = encrypt(body.api_key) if body.api_key else None


@router.post("/providers", response_model=ProviderOut, status_code=201)
async def create_provider(body: ProviderIn, _: Admin, db: Db):
    row = Provider(api_key_encrypted=None)
    _apply_provider(row, body)
    db.add(row)
    await db.commit()
    return row


@router.put("/providers/{id_}", response_model=ProviderOut)
async def update_provider(id_: Id, body: ProviderIn, _: Admin, db: Db):
    row = await _get(db, Provider, id_, "Provider")
    _apply_provider(row, body)
    await db.commit()
    return row


@router.delete("/providers/{id_}", status_code=204)
async def delete_provider(id_: Id, _: Admin, db: Db):
    await _delete(db, await _get(db, Provider, id_, "Provider"))


@router.get("/providers/{id_}/installed-models", response_model=list[str])
async def installed_models(id_: Id, _: Admin, db: Db):
    """Also serves as the connection test."""
    row = await _get(db, Provider, id_, "Provider")
    return await build_provider(row.type, row.base_url, row.api_key_encrypted).list_models()


# Models


@router.get("/models", response_model=list[ModelOut])
async def list_models(_: CurrentUser, db: Db):
    return (await db.scalars(select(Model).order_by(Model.name))).all()


@router.post("/models", response_model=ModelOut, status_code=201)
async def create_model(body: ModelIn, _: Admin, db: Db):
    await _get(db, Provider, body.provider_id, "Provider")
    row = Model(**body.model_dump())
    db.add(row)
    await db.commit()
    return row


@router.put("/models/{id_}", response_model=ModelOut)
async def update_model(id_: Id, body: ModelIn, _: Admin, db: Db):
    row = await _get(db, Model, id_, "Model")
    await _get(db, Provider, body.provider_id, "Provider")
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    await db.commit()
    return row


@router.delete("/models/{id_}", status_code=204)
async def delete_model(id_: Id, _: Admin, db: Db):
    await _delete(db, await _get(db, Model, id_, "Model"))


# Task routing


@router.get("/endpoints", response_model=list[EndpointOut])
async def list_endpoints(_: CurrentUser, db: Db):
    return (await db.scalars(select(Endpoint).order_by(Endpoint.task))).all()


@router.put("/endpoints/{task}", response_model=EndpointOut)
async def update_endpoint(task: Task, body: EndpointIn, _: Admin, db: Db):
    if body.model_id is not None:
        await _get(db, Model, body.model_id, "Model")
    row = await db.get(Endpoint, task)
    if row is None:
        row = Endpoint(task=task)
        db.add(row)
    row.model_id, row.prompt, row.enabled = body.model_id, body.prompt, body.enabled
    await db.commit()
    return row


# Request logs


@router.get("/logs/filters", response_model=LogFilters)
async def log_filters(_: CurrentUser, db: Db):
    """The values that appear in the logs, for the filter lists."""
    sources = await db.scalars(select(RequestLog.source).distinct().order_by(RequestLog.source))
    models = await db.scalars(select(RequestLog.model).distinct().order_by(RequestLog.model))
    return LogFilters(sources=sources.all(), models=models.all())


@router.get("/logs", response_model=list[RequestLogOut])
async def list_logs(
    _: CurrentUser,
    db: Db,
    before: Id | None = None,
    source: str | None = None,
    model: str | None = None,
    result: LogResult | None = None,
):
    query = select(RequestLog).order_by(RequestLog.id.desc()).limit(100)
    if before:
        query = query.where(RequestLog.id < before)
    if source:
        query = query.where(RequestLog.source == source)
    if model:
        query = query.where(RequestLog.model == model)
    if result:
        query = query.where(IS_PROBLEM if result == "problem" else RequestLog.status == result)
    return (await db.scalars(query)).all()
