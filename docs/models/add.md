# Add and choose models

Models run in Ollama. You download one there, add it to Switchyard, then choose what it is used for.

## Add a model

1. Find one at [ollama.com/library](https://ollama.com/library).
2. Download it on the computer that runs Ollama:

   ```
   ollama pull qwen3:8b
   ```

   If the installer put Ollama in Docker, run this in the Switchyard folder instead: `docker compose exec ollama ollama pull qwen3:8b`
3. In Switchyard, click **Endpoints**, then **Models**, then **Add model**. Choose it from the list and save.

It now appears in the list on the Chat page.

## Choose what it is used for

Under **Endpoints**, each task has one model: **General chat**, **Coding** and **Image to text**. Click **Edit** to change it. Apps that use the task switch to the new model without any change on their side.

## What size fits

A model has to fit in memory, with room left for its context and other programs. The download size on Ollama's site is a good first guess at what it needs.

| Computer | Start with |
|---|---|
| Ordinary laptop, no graphics card | `llama3.2:3b` (2 GB) |
| 16 GB Mac, or a graphics card with 8 GB | `qwen3:8b` (about 5 GB) |
| 24 GB Mac, or a graphics card with 12 to 16 GB | `qwen3:14b` (about 9 GB) |

Run `ollama ps` while the model answers. `100% GPU` means it fits on the graphics chip. If it mentions CPU, use a smaller model or a shorter [context length](./settings.md#context-length).

Ollama unloads a model after a few minutes without use, which frees its memory. See [Stay loaded for](./settings.md).
