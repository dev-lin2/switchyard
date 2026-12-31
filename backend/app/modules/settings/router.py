from fastapi import APIRouter

from app.modules.auth.deps import Admin, CurrentUser, Db
from app.modules.settings.service import RuntimeSettings, get_runtime_settings, put_value

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=RuntimeSettings)
async def read_settings(_: CurrentUser, db: Db):
    return await get_runtime_settings(db)


@router.put("", response_model=RuntimeSettings)
async def write_settings(body: RuntimeSettings, _: Admin, db: Db):
    await put_value(db, "runtime", body.model_dump())
    return body
