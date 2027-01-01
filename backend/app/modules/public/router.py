"""The API that other applications call, with an API key."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPBearer

from app.core.schemas import Id
from app.modules.agents import service as agents
from app.modules.agents.schemas import RunDetail, RunIn, RunOut
from app.modules.auth.deps import Db, require_scope
from app.modules.auth.models import ApiKey
from app.modules.endpoints import service
from app.modules.public import catalog, openai
from app.modules.public.schemas import ChatIn, ChatOut, ErrorOut, InvalidOut, ModelList, ModelOut, OcrOut
from app.modules.settings.service import get_runtime_settings

# Only tells the API reference to offer an Authorize button. require_scope() does the real check.
api_key_field = HTTPBearer(auto_error=False, description="An API key from the Access page. It starts with swyd_.")
PROBLEMS = {
    400: "The request could not be read, for example because its JSON is broken.",
    401: "The API key is missing, wrong or revoked.",
    403: "This API key is not allowed to do this.",
    404: "It does not exist, or this API key cannot use it.",
    409: "The agent is turned off.",
    413: "The file is too large or has too many pages.",
    415: "The file is not a PDF or a supported picture.",
    422: "Something in the request is missing or wrong.",
    429: "Too many requests for this API key.",
    502: "The model server failed.",
    503: "The task is turned off, has no model, or the model is busy.",
    504: "The model took too long.",
}


def problems(*statuses: int) -> dict:
    """The errors an endpoint may return, for the API reference."""
    return {
        status: {"model": ErrorOut | InvalidOut if status == 422 else ErrorOut, "description": PROBLEMS[status]}
        for status in statuses
    }


router = APIRouter(prefix="/v1", dependencies=[Depends(api_key_field)], responses=problems(401, 403, 422, 429))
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


@router.get("/models", response_model=ModelList, tags=["Models"])
async def list_models(key: AnyKey, db: Db):
    """Everything this API key can use as 'model' right now."""
    return ModelList(data=[_model_out(e) for e in await catalog.list_entries(db, key)])


@router.get("/models/{model_id:path}", response_model=ModelOut, tags=["Models"], responses=problems(404))
async def read_model(model_id: str, key: AnyKey, db: Db):
    """One entry from the list above. Returns 404 when this API key cannot use it."""
    for entry in await catalog.list_entries(db, key):
        if entry.id == model_id:
            return _model_out(entry)
    raise catalog.unknown_model(model_id)


# The answer format is only described here, because the reply may be a stream.
@router.post(
    "/chat/completions",
    tags=["Chat"],
    responses=problems(400, 404, 502, 503, 504)
    | {
        200: {
            "model": ChatOut,
            "content": {"text/event-stream": {}},
            "description": "The answer. With `stream`, it arrives as server-sent events.",
        }
    },
)
async def chat_completions(body: ChatIn, key: AnyKey, db: Db):
    """
    Works with OpenAI SDKs and coding tools. Set base_url to this server's `/v1`.

    Put your instructions in a `system` message. To get JSON back, set `response_format`, for example
    `{"type": "json_schema", "json_schema": {"name": "answer", "schema": {...}}}`.
    """
    messages, tools, format_ = openai.to_messages(body.messages), openai.to_tools(body), openai.to_format(body)
    target = await catalog.resolve(db, key, body.model)
    target.call.format = format_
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


@router.post("/ocr", response_model=OcrOut, tags=["Image to text"], responses=problems(400, 413, 415, 502, 503, 504))
async def ocr(
    file: UploadFile,
    key: OcrKey,
    db: Db,
    prompt: Annotated[
        str | None,
        Form(
            max_length=10_000,
            description="What to do with each page. Replaces the admin's prompt.",
            examples=["Extract the invoice details."],
        ),
    ] = None,
    json_schema: Annotated[
        str | None,
        Form(
            max_length=20_000,
            description="A JSON Schema, as text. Each page's answer is then in 'data'. Clear it for plain text.",
            examples=['{"type": "object", "properties": {"total": {"type": "number"}}, "required": ["total"]}'],
        ),
    ] = None,
    read_as_image: Annotated[
        bool,
        Form(
            description="Always use the model, even when a PDF page contains text. Slower. "
            "Use it when that text is wrong or incomplete."
        ),
    ] = False,
):
    """
    Reads an image or PDF. Send only `file` to get plain text.

    PDF pages that already contain text are returned at once, without a model. Scans and pictures go to the model,
    which can take minutes. So does everything when you send `prompt` or `json_schema`.

    To get JSON, send `json_schema` too. Pages are read one at a time, so a PDF gives one JSON answer per page.
    The schema fixes the shape, not the facts: models can misread values, so check the ones that matter.
    """
    limit = (await get_runtime_settings(db)).max_upload_mb * 1024 * 1024
    return await service.image_to_text(db, await file.read(limit + 1), key.name, prompt, json_schema, read_as_image)


@router.post(
    "/agents/{agent_id}/runs",
    response_model=RunOut,
    status_code=202,
    tags=["Agents"],
    responses=problems(400, 404, 409),
)
async def start_run(agent_id: Id, body: RunIn, key: AgentKey, db: Db):
    """
    Starts an agent and returns at once, before it has finished.

    Read the run every few seconds until its `status` is `succeeded`, `failed` or `cancelled`.
    """
    return await agents.start_run(db, agent_id, body.input, key.id)


@router.get("/runs/{run_id}", response_model=RunDetail, tags=["Agents"], responses=problems(404))
async def read_run(run_id: Id, key: AgentKey, db: Db):
    """The status, steps and result of a run. An API key sees only the runs it started."""
    return await agents.run_detail(db, await agents.get_run(db, run_id, key.id))


@router.post("/runs/{run_id}/cancel", response_model=RunOut, tags=["Agents"], responses=problems(404))
async def cancel_run(run_id: Id, key: AgentKey, db: Db):
    """Stops a run. One in progress shows `cancelling` until it stops. A finished run is not changed."""
    return await agents.cancel_run(db, await agents.get_run(db, run_id, key.id))
