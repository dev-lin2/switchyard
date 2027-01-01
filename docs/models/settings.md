# Model settings

Open **Endpoints**, then **Models**, then **Edit**.

| Setting | What it does |
|---|---|
| **Context length** | How much the model can see at once: instructions, earlier messages and its answer |
| **Max output tokens** | The longest answer. Longer ones are cut off |
| **Requests at once** | How many it answers at the same time. Others wait |
| **Stay loaded for** | How long it stays in memory after use. `5m`, `1h`, `-1` for always, `0` for never |
| **Timeout** | How many seconds to wait for an answer |
| **Temperature** | Lower is more predictable, higher is more varied. Blank uses the model's own |

A token is about three quarters of an English word.

## Context length

Ollama silently drops the start of anything longer than this. The model then misses your instructions, or the start of the chat.

| Use | Choose |
|---|---|
| Short chats | 4,096 |
| Chat and documents | 8,192 |
| Coding tools | 16,384 or more |

Longer context needs more memory and is slower, so raise it only when you need it.

## Good settings for coding tools

| Setting | Value |
|---|---|
| Context length | 16,384 |
| Max output tokens | 4096 |
| Timeout | 900 |
| Stay loaded for | `30m` |
