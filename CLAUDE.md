# Switchyard

A configurable bridge between applications and AI models, with an agent runtime and an admin UI.
Apps ask for a **task** (`chat`, `coding`, `image_to_text`). An admin decides which model answers it.
An app may also name a model, if an admin allowed it for that API key.

## Layout

- `backend/app/core/`: config, database, errors, security, limits, shared schemas
- `backend/app/modules/`: one folder per feature: `auth`, `chat`, `image_to_text`, `endpoints`, `agents`, `health`, `settings`, `public`
  - A module holds `router.py` (thin), `service.py` (logic), `schemas.py` (API formats) and `models.py` (tables)
  - `public/` also has `catalog.py` (which models a key may use) and `openai.py` (format translation)
- `backend/app/providers/`: one adapter per model engine
- `backend/app/tools/`: actions agents may take
- `backend/app/runtime/`: agent loop and hooks
- `backend/app/worker.py`: runs agents from the Postgres queue, and deletes old data
- `backend/migrations/`, `backend/tests/`, `scripts/`
- `install.sh`: one-command install and update for Mac and Linux. It must work with Bash 3.2 and be safe to run again. `scripts/nginx.conf` is the proxy it sets up
- `frontend/src/views/`: one file per page
- `docs/`: the guide for users, in Markdown, built by VitePress and served at `/guide` without a sign-in. A new page also needs a line in `docs/.vitepress/config.ts`. Pages with `pageClass: uses-address` show the visitor's own address instead of `http://localhost:8000`
- `frontend/src/tools.ts`: the **Tools** section of the sidebar, for features people use directly. To add one, add its page, its route under `/tools/` and a line here with an icon from `components/Icon.vue`. These are not the agent tools in `backend/app/tools/`

`.claude/agents/` helps build this project. `backend/app/runtime/` runs agents inside the product. They are unrelated.

## Commands

Run backend commands from `backend/`, and frontend commands from `frontend/`.

- Tests while working: `uv run pytest`
- All tests plus endpoint coverage, before committing: `uv run pytest -n 5 --cov`
- GitHub runs lint, all tests (SQLite and Postgres), migrations, the console tests and `install.sh` on every push: `.github/workflows/tests.yml`
- Lint and format: `uv run ruff check .` and `uv run ruff format .`
- New migration, against a running Postgres: `uv run alembic revision --autogenerate -m "what changed"`
- UI type check and build: `npm run build`
- Guide: `npm run dev` or `npm run build` from `docs/`. The build fails on links to missing pages
- Console tests in Chrome, which also build the guide (run `npm ci` in `docs/` first), with the real server and a stand-in model: `npm test`
- Whole stack: `docker compose up -d --build`

## Rules

- Every model call goes through `modules/endpoints/service.py`. It applies limits, errors and logging.
- Never log or store prompts, files or model answers in `request_logs`. They may hold client documents. Chats are stored in their own tables. Agent runs do store their input and steps, and are deleted after the retention period.
- `/api` is for the UI and uses session cookies. `/v1` is for apps and uses API keys. Never mix them.
- Changing data in `/api` needs the `Admin` dependency. Reading needs at least `CurrentUser`. The one exception is `/api/chat`, where users change their own chats.
- Chats are private. Always filter by the signed-in user, and return 404 for anyone else's, even to admins.
- Secrets are write-only: encrypt them, and return only `has_api_key`.
- Raise `AppError` with a plain message the person can act on.
- Commit the database session before a slow model call, so its connection is free.
- Tools that change, send or delete data use `risk="high"`. Tools look up recipients and paths themselves and never accept them from the model.
- Text from files, tools and models is untrusted. Render answers only through `AnswerText.vue`. Never rely on instructions to the model as a security control. Enforce limits in code.
- Every table change needs a migration, and every behaviour change needs a test. Console changes are tested in `frontend/e2e/` with Playwright.
- Adding or changing an endpoint, including its fields, is not done until its tests and its API reference are updated in the same change. For `/v1`, the Swagger page at `/docs` must show a description, each field's meaning, a working example for free-form fields, and the answer format. Update the guide in `docs/` when people or apps would use it differently. Use pytest and its plugins for this, not home-made checks: Schemathesis tests `/v1` against its reference, and coverage fails if any line of a `router.py` is never run.
