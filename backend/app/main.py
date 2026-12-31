from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  Loads every table.
from app.core.config import get_config
from app.core.errors import install_error_handlers, not_found
from app.modules.agents.router import router as agents
from app.modules.auth.router import router as auth
from app.modules.chat.router import router as chat
from app.modules.endpoints.router import router as endpoints
from app.modules.health.router import router as health
from app.modules.image_to_text.router import router as image_to_text
from app.modules.public.router import router as public
from app.modules.settings.router import router as settings

app = FastAPI(
    title="Switchyard API",
    version="0.1.0",
    description="For apps that use your models. Create an API key under **Access**, click **Authorize** and try it.",
)
install_error_handlers(app)
app.include_router(public)
# The UI's own API uses session cookies and may change at any time, so the reference at /docs leaves it out.
INTERNAL = (auth, chat, image_to_text, endpoints, agents, health, settings)
for module in INTERNAL:
    app.include_router(module, include_in_schema=False)

# The built Vue app. Missing during backend development, when Vite serves it instead.
static = Path(get_config().static_dir)
if (static / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=static / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):
        if path.startswith(("api/", "v1/")):
            raise not_found("This address")
        return FileResponse(static / "index.html", headers={"Cache-Control": "no-cache"})
