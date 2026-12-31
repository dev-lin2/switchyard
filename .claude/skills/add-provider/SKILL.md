---
name: add-provider
description: Add support for a new kind of model engine, such as vLLM, OpenAI-compatible servers or Amazon Bedrock.
---

1. Create `backend/app/providers/<type>.py` with a subclass of `Provider`. Use `ollama.py` as the example.
2. Implement `stream` and `list_models`. Implement `loaded_models` only if the engine reports memory use.
3. Turn every engine failure into `ProviderError` with a plain message. Never include the API key.
4. Set `truncated=True` on the last chunk when the output limit was reached.
5. Register it in `PROVIDERS` in `registry.py`. The UI lists it automatically.
6. Test text, images, tool calls, truncation and an unreachable server, using `httpx.MockTransport` or a stub.
