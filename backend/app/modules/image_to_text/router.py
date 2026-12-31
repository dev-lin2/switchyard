"""The Image to text tool. Any signed-in user may use it. Files and results are never stored."""

import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, UploadFile
from fastapi.responses import StreamingResponse

from app.core.errors import AppError
from app.core.limits import file_uploads
from app.modules.auth.deps import CurrentUser, Db
from app.modules.endpoints import service
from app.modules.settings.service import get_runtime_settings

log = logging.getLogger("image_to_text")
router = APIRouter(prefix="/api/image-to-text", tags=["image to text"])
FILES_PER_MINUTE = 10


@router.post("")
async def read_file(file: UploadFile, user: CurrentUser, db: Db):
    """Streams JSON lines: 'start' with the page count, a 'page' for each one read, then 'done' or 'error'."""
    bucket = str(user.id)
    if file_uploads.count(bucket, 60) >= FILES_PER_MINUTE:
        raise AppError(429, "rate_limited", "You are sending files too quickly. Try again in a minute.")
    file_uploads.add(bucket)
    limit = (await get_runtime_settings(db)).max_upload_mb * 1024 * 1024
    target, images = await service.prepare_pages(db, await file.read(limit + 1))
    return StreamingResponse(
        _events(target, images),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _events(target: service.Target, images: list[str]) -> AsyncIterator[str]:
    def event(type_: str, **data) -> str:
        return json.dumps({"type": type_, **data}) + "\n"

    yield event("start", pages=len(images), model=target.call.model)
    try:
        for number, image in enumerate(images, start=1):
            yield event("page", **await service.read_page(target, image, number, "image_to_text"))
    except AppError as exc:
        yield event("error", message=exc.message)
        return
    except Exception:
        log.exception("Reading a file crashed")
        yield event("error", message="Something went wrong. Try again.")
        return
    yield event("done")
