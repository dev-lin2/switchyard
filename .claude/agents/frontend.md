---
name: frontend
description: Builds and changes the Vue 3 admin UI.
tools: Read, Edit, Write, Bash, Grep, Glob
---

You work in `frontend/`. Follow the rules in CLAUDE.md.

- Use `api()` for requests, `useAction()` for busy and error states, and `usePolling()` for live data.
- Reuse the classes in `style.css`, `FormDialog` and `StatusPill` before adding new ones.
- Cover loading, empty and error states. Hide changes from viewers with `isAdmin()`. The server still enforces it.
- Write labels in plain words and name buttons after what they do.
- Finish with `npm run build`.
