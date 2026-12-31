"""First-run data. Safe to run on every start: it never overwrites anything you changed."""

import asyncio

from sqlalchemy import func, select

from app import models  # noqa: F401
from app.core.config import get_config
from app.core.db import SessionLocal, engine
from app.core.security import hash_password
from app.modules.auth.models import User
from app.modules.auth.schemas import UserIn
from app.modules.endpoints.models import Endpoint, Model, Provider


async def seed() -> None:
    config = get_config()
    async with SessionLocal() as db:
        if not await db.scalar(select(func.count()).select_from(User)):
            admin = UserIn(email=config.admin_email, password=config.admin_password, role="admin")
            db.add(User(email=admin.email, password_hash=hash_password(admin.password), role="admin"))
            print(f"Created admin {admin.email}")
        if not await db.scalar(select(func.count()).select_from(Endpoint)):
            provider = Provider(name="Local Ollama", type="ollama", base_url=config.ollama_base_url)
            db.add(provider)
            await db.flush()
            ocr = Model(provider_id=provider.id, name=config.ocr_model, num_predict=4096, keep_alive="30m")
            db.add(ocr)
            chat = None
            if config.chat_model:
                chat = Model(provider_id=provider.id, name=config.chat_model)
                db.add(chat)
            await db.flush()
            db.add(Endpoint(task="image_to_text", model_id=ocr.id, prompt="Text Recognition:"))
            db.add(Endpoint(task="chat", model_id=chat.id if chat else None, prompt=""))
            db.add(Endpoint(task="coding", model_id=None, prompt=""))
            print("Created the default provider, models and endpoints")
        await db.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
