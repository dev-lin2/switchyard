"""What an API key may put in 'model': a task, or a model an admin allowed for that key."""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.modules.auth.models import ApiKey
from app.modules.endpoints import service
from app.modules.endpoints.models import Endpoint, Model

CHAT_TASKS = ("chat", "coding")


@dataclass(frozen=True)
class Entry:
    id: str
    type: str  # task | model
    model: Model


def _full_name(model: Model) -> str:
    return f"{model.provider.name}/{model.name}"


def _plain_name_is_clear(model: Model, key: ApiKey) -> bool:
    others = {name for m in key.models if m.id != model.id for name in (m.name, _full_name(m))}
    return model.name not in others and model.name not in CHAT_TASKS


def _find_model(key: ApiKey, name: str) -> Model | None:
    """'server/model' always works. The plain name works while only one allowed model has it."""
    for model in key.models:
        if _full_name(model) == name:
            return model
    matches = [m for m in key.models if m.name == name]
    if len(matches) > 1:
        options = " or ".join(f"'{_full_name(m)}'" for m in sorted(matches, key=lambda m: m.id))
        raise AppError(422, "model_ambiguous", f"Several servers have '{name}'. Use {options}.")
    return matches[0] if matches else None


async def list_entries(db: AsyncSession, key: ApiKey) -> list[Entry]:
    """Only what would work right now."""
    entries = []
    for task in CHAT_TASKS:
        endpoint = await db.get(Endpoint, task) if task in key.scopes else None
        if endpoint is None or not endpoint.enabled or endpoint.model_id is None:
            continue
        model = await db.get(Model, endpoint.model_id)
        if model is not None and model.available:
            entries.append(Entry(task, "task", model))
    for model in sorted(key.models, key=lambda m: m.id):
        if model.available:
            entries.append(Entry(model.name if _plain_name_is_clear(model, key) else _full_name(model), "model", model))
    return entries


async def resolve(db: AsyncSession, key: ApiKey, requested: str | None) -> service.Target:
    """Without a name, the key's first task is used."""
    task = requested or next((t for t in CHAT_TASKS if t in key.scopes), None)
    if task is None:
        raise AppError(422, "model_required", "Set 'model'. GET /v1/models lists what this API key can use.")
    if task in CHAT_TASKS:
        if task not in key.scopes:
            raise AppError(403, "scope_denied", f"This API key is not allowed to use '{task}'.")
        return await service.resolve(db, task)
    model = _find_model(key, task)
    if model is None or not model.available:
        # The same answer for unknown and forbidden, so a key cannot find out what else exists.
        raise unknown_model(task)
    return await service.resolve_direct(db, model)


def unknown_model(name: str) -> AppError:
    message = f"Model '{name}' is not available to this API key. GET /v1/models lists what is."
    return AppError(404, "model_not_found", message)
