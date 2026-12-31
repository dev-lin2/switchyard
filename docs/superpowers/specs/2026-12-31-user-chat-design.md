# Personal chat, and the rename to Switchyard

**Why:** people want to try different models and find which suits their needs, in a familiar chat page.

**Goals:** private saved chats for every signed-in user, a model picker, streamed answers, and a visible status
(waiting, thinking, writing). **Not included:** files, agents, side-by-side comparison, sharing.

## Approaches

- **A. Stream directly and save (chosen).** Reuses the current streaming code. Leaving the page stops the answer and keeps what was written.
- **B. Generate in the worker.** Answers survive leaving the page, but it needs far more moving parts.
- **C. Stream without saving.** Simplest, but there is no history to compare models with.

## Design

- Tables `conversations` and `chat_messages`. An answer row is saved as `stopped` before the model is called and
  updated at the end, so message order is fixed and a crash leaves a sensible state.
- `/api/chat/*` uses `CurrentUser`. Every query filters by owner. Someone else's chat returns 404, for admins too.
- Model calls go through `endpoints/service.py`. The chat endpoint's system prompt and on/off switch apply.
- The picker lists enabled models, except one used only for image to text.
- Events are JSON lines: `start`, `thinking`, `text`, `done`.
- Answers are untrusted. Markdown is sanitized with an allowlist, and images are not loaded.
- Chats unused for `chat_retention_days` (90 by default) are deleted by the worker.
- Builder's calls: 30 messages a minute per user. Long chats rely on Ollama to drop the oldest messages.
- Rename: visible names, package names and the Docker project. The database name, session cookie, volume and folder stay.
