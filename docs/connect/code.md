---
pageClass: uses-address
---

# Your own code

Chat works with OpenAI's SDKs. [Create an API key](./api-key.md) first. To see and try every call, open the <a href="/docs" target="_blank">API reference</a>, click **Authorize** and paste the key. That page loads its viewer from the internet.

## Send a message

```bash
curl http://localhost:8000/v1/chat/completions -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"chat","messages":[{"role":"user","content":"Hello"}]}'
```

In Python, after `pip install openai`:

```python
import os
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key=os.environ["KEY"])

answer = client.chat.completions.create(
    model="chat",
    messages=[
        {"role": "system", "content": "Answer in one short sentence."},
        {"role": "user", "content": "What is an accrual?"},
    ],
)
print(answer.choices[0].message.content)
```

It covers text, streaming and tool calls, not images. Your app runs the tools, never Switchyard.

## Choose a model

```bash
curl http://localhost:8000/v1/models -H "Authorization: Bearer $KEY"
```

This lists what the key can use now. Put one of those ids in `model`:

- **A task**, `chat` or `coding`. An admin picks the model behind it and can change it without touching your app.
- **A model name**, such as `qwen3:8b`. The task's system prompt is not added.

Leave `model` out to use the key's first task. A model name the key cannot use returns 404. If two servers have the same model, use `server name/model name`.

## Get JSON back

Describe the fields in a message, and fix their shape with `response_format`:

```python
answer = client.chat.completions.create(
    model="chat",
    messages=[{"role": "user", "content": "Give the name and capital of Japan."}],
    response_format={
        "type": "json_schema",
        "json_schema": {
            "name": "country",
            "schema": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "capital": {"type": "string"}},
                "required": ["name", "capital"],
            },
        },
    },
)
```

The schema fixes the shape, not the facts. Check important values.

## Run an agent

The key needs **Agents**. Agents have only two read-only example tools for now.

```bash
curl http://localhost:8000/v1/agents/1/runs -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" -d '{"input":"Is 201912345K a valid UEN format?"}'
curl http://localhost:8000/v1/runs/1 -H "Authorization: Bearer $KEY"
```

The first call starts a run and returns its `id`. Use that id in the second to get the result.
