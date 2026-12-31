"""The API that other applications call, with an API key."""

from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import StreamingResponse

from app.modules.agents import service as agents
from app.modules.agents.schemas import RunDetail, RunIn, RunOut
from app.modules.auth.deps import Db, require_scope
from app.modules.auth.models import ApiKey
from app.modules.endpoints import service
from app.modules.public import catalog, openai
from app.modules.public.schemas import ChatIn, ModelList, ModelOut, OcrOut
from app.modules.settings.service import get_runtime_settings

router = APIRouter(prefix="/v1", tags=["public API"])
AnyKey = Annotated[ApiKey, Depends(require_scope())]  # The catalog decides which models it may use.
OcrKey = Annotated[ApiKey, Depends(require_scope("image_to_text"))]
AgentKey = Annotated[ApiKey, Depends(require_scope("agents"))]


def _model_out(entry: catalog.Entry) -> ModelOut:
    return ModelOut(
        id=entry.id,
        type=entry.type,
        context_length=entry.model.num_ctx,
        max_output_tokens=entry.model.num_predict,
    )


@router.get("/models", response_model=ModelList)
async def list_models(key: AnyKey, db: Db):
    """Everything this API key can use as 'model' right now."""
    return ModelList(data=[_model_out(e) for e in await catalog.list_entries(db, key)])


@router.get("/models/{model_id:path}", response_model=ModelOut)
async def read_model(model_id: str, key: AnyKey, db: Db):
    for entry in await catalog.list_entries(db, key):
        if entry.id == model_id:
            return _model_out(entry)
    raise catalog.unknown_model(model_id)


@router.post("/chat/completions")
async def chat_completions(body: ChatIn, key: AnyKey, db: Db):
    """Works with OpenAI SDKs and coding tools. Set base_url to this server's /v1."""
    messages, tools = openai.to_messages(body.messages), openai.to_tools(body)
    target = await catalog.resolve(db, key, body.model)
    if body.temperature is not None:
        target.call.temperature = body.temperature
    limit = body.max_completion_tokens or body.max_tokens
    if limit is not None:
        target.call.num_predict = min(limit, target.call.num_predict)
    messages = service.with_system_prompt(target, messages)
    base = openai.new_reply(target.call.model)

    if body.stream:
        with_usage = bool(body.stream_options and body.stream_options.include_usage)
        return StreamingResponse(
            openai.stream_completion(target, messages, tools, key.name, base, with_usage),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return openai.completion(base, await service.chat(target, messages, key.name, tools))


@router.post("/ocr", response_model=OcrOut)
async def ocr(file: UploadFile, key: OcrKey, db: Db):
    """Send an image or PDF as multipart form data in the field 'file'."""
    limit = (await get_runtime_settings(db)).max_upload_mb * 1024 * 1024
    return await service.image_to_text(db, await file.read(limit + 1), key.name)


@router.post("/agents/{agent_id}/runs", response_model=RunOut, status_code=202)
async def start_run(agent_id: int, body: RunIn, key: AgentKey, db: Db):
    return await agents.start_run(db, agent_id, body.input, key.id)


@router.get("/runs/{run_id}", response_model=RunDetail)
async def read_run(run_id: int, key: AgentKey, db: Db):
    return await agents.run_detail(db, await agents.get_run(db, run_id, key.id))


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
async def cancel_run(run_id: int, key: AgentKey, db: Db):
    return await agents.cancel_run(db, await agents.get_run(db, run_id, key.id))
