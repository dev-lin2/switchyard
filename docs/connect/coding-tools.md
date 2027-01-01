---
pageClass: uses-address
---

# Coding tools

1. Under **Endpoints**, choose a model for the **Coding** task, such as `qwen3:8b`. Use these [settings for coding](../models/settings.md#good-settings-for-coding-tools).
2. [Create an API key](./api-key.md) that can use **Coding**.
3. Point the tool at `http://localhost:8000/v1` with the model name `coding`.

Coding tools send long prompts, so the first answer can take minutes without a good graphics card.

## Aider

In PowerShell:

```powershell
$env:OPENAI_API_BASE = "http://localhost:8000/v1"
$env:OPENAI_API_KEY = "your key"
aider --model openai/coding
```

On a Mac or Linux:

```bash
export OPENAI_API_BASE=http://localhost:8000/v1
export OPENAI_API_KEY="your key"
aider --model openai/coding
```

## OpenCode

Put this in `opencode.json` in your project, and the key in the `SWITCHYARD_API_KEY` environment variable:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "model": "switchyard/coding",
  "provider": {
    "switchyard": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Switchyard",
      "options": { "baseURL": "http://localhost:8000/v1", "apiKey": "{env:SWITCHYARD_API_KEY}" },
      "models": { "coding": { "name": "Coding", "tool_call": true, "limit": { "context": 16384, "output": 4096 } } }
    }
  }
}
```

Keep `context` and `output` the same as the model's settings in Switchyard.

## What works

Tested with Aider 0.86.2 and OpenCode 1.19.6. Claude Code is not supported, because it needs Anthropic's API format. `tool_choice` accepts only `auto` and `none`.

If the tool prints JSON instead of working, or forgets what you said, raise the [context length](../models/settings.md#context-length).
