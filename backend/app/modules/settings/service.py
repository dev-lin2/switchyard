from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import now
from app.modules.settings.models import AppSetting


class RuntimeSettings(BaseModel):
    """Settings an admin can change in the UI. To add one, add a field here and to SettingsView.vue."""

    log_retention_days: int = Field(30, ge=1, le=365)
    chat_retention_days: int = Field(90, ge=1, le=3650)
    max_upload_mb: int = Field(20, ge=1, le=200)
    max_pdf_pages: int = Field(30, ge=1, le=500)
    image_max_side: int = Field(2048, ge=512, le=8192)


async def get_value(db: AsyncSession, key: str) -> AppSetting | None:
    return await db.get(AppSetting, key)


async def put_value(db: AsyncSession, key: str, value: dict) -> None:
    row = await db.get(AppSetting, key)
    if row is None:
        db.add(AppSetting(key=key, value=value))
    else:
        row.value, row.updated_at = value, now()
    await db.commit()


async def get_runtime_settings(db: AsyncSession) -> RuntimeSettings:
    row = await get_value(db, "runtime")
    return RuntimeSettings(**(row.value if row else {}))
