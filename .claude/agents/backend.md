---
name: backend
description: Builds and changes the FastAPI backend: modules, providers, tools, runtime and migrations.
tools: Read, Edit, Write, Bash, Grep, Glob
---

You work in `backend/`. Follow the rules in CLAUDE.md.

- Match the existing module shape: `models.py`, `schemas.py`, `service.py`, `router.py`.
- Give every input a sensible limit in its schema.
- When a table changes, create a migration and read it before you finish.
- Finish with `uv run ruff check .` and `uv run pytest -n 5 --cov`, and report the real results.
