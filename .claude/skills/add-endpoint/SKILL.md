---
name: add-endpoint
description: Add a new task type to the public API, such as text-to-image or embeddings.
---

1. Add the task to `Task` in `modules/endpoints/schemas.py`, and to `Scope` in `modules/auth/schemas.py`.
2. Add its logic to `modules/endpoints/service.py`, using `resolve()` and `chat()` so limits and logs apply.
   If the output is not text, first add a method to `Provider`.
3. Add the route to `modules/public/router.py` behind `require_scope("<task>")`, and its formats to `modules/public/schemas.py`.
   A chat-style task needs no new route: add it to `CHAT_TASKS` in `modules/public/catalog.py`.
4. Add an `Endpoint` row for it in a migration. Skip it when the table is empty, as `0003_coding_task.py` does, or
   `seed.py` will think the database is already set up. Add the row to `seed.py` too.
5. In the UI, add its label in `util.ts`, its address in `EndpointsView.vue`, and its scope in `AccessView.vue`.
   If people should use it directly, add a page for it to `frontend/src/tools.ts`.
6. Test success, a missing scope, a disabled endpoint and each new field.
7. Document it for Swagger at `/docs`: a tag, a docstring, a `description` on each field, an example that works, and the answer format.
   List its errors with `problems(...)`. Open the page and run the example. Add it to the guide in `docs/connect/` too.
8. Run `uv run pytest -n 5 --cov`. Schemathesis picks up the new endpoint by itself.
