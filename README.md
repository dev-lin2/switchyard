![Switchyard](docs/images/banner.svg)

# Switchyard

[![Tests](https://github.com/dev-lin2/switchyard/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/dev-lin2/switchyard/actions/workflows/tests.yml)

One place to connect your apps to AI models, run agents, and see what is happening.

**New to this kind of software?** Follow the step-by-step guide in [INSTALL.md](INSTALL.md).

## Start

On a Mac or a Linux server, one command installs everything and prints your password:

```bash
curl -fsSL https://raw.githubusercontent.com/dev-lin2/switchyard/main/install.sh | bash -s -- --email you@example.com --port 8003
```

- **Put nginx in front:** add `--nginx 1111`, and people open `http://server-ip:1111`. Port 8003 stays closed to other computers.
- **Update later:** run the same command again. Your data, password and settings stay.
- **Ollama:** on a Mac it runs outside Docker, so it can use the graphics chip. On Linux it runs in Docker unless the server already has one that Docker can reach. Use another computer's with `--ollama http://192.168.1.20:11434`.
- **All options:** `--help`. To read the script first, open [install.sh](install.sh).

A Mac needs Docker Desktop installed and open first. On Linux, the script offers to install Docker.

### By hand

You need Docker, and Ollama running on the same computer.

```bash
ollama pull glm-ocr
python3 scripts/init_env.py you@example.com     # prints your admin password
docker compose up -d --build
```

Open http://localhost:8000 and sign in. OCR works right away. For chat, go to **Endpoints**, then **Models**, and add one you have pulled, then choose it for the General chat task.

To show the computer's RAM and disk on the Overview page, keep this running outside Docker (it needs [uv](https://docs.astral.sh/uv/)):

```bash
uv run scripts/host_metrics.py
```

## Tools

Everyone who signs in can use these, from the **Tools** section of the sidebar.

**Chat** is private to each person. They can pick any enabled model, except one used only for image to text, and each answer shows which model wrote it. Chats are saved in the database and deleted after 90 days without a new message. Change that under **Settings**.

**Image to text** reads PDFs and images one page at a time and shows each page when it is ready. PDF pages that already contain text are instant, because no model is needed. Scans and pictures go to the model. Table columns in PDF text are separated only by spaces. If text is wrong or missing, tick **Read PDF pages as images**. Files and results are not stored, so copy or download the text before leaving the page.

## Call it from your apps

Create an API key under **Access**. To see and try every call, open the Swagger page at http://localhost:8000/docs, click **Authorize** and paste the key. The page loads its viewer from the internet.

```bash
curl http://localhost:8000/v1/ocr -H "Authorization: Bearer $KEY" -F file=@scan.pdf

curl http://localhost:8000/v1/chat/completions -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" -d '{"messages":[{"role":"user","content":"Hello"}]}'

curl http://localhost:8000/v1/agents/1/runs -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" -d '{"input":"Is 201912345K a valid UEN format?"}'
curl http://localhost:8000/v1/runs/1 -H "Authorization: Bearer $KEY"
```

Chat also works with OpenAI SDKs: set the base URL to `http://localhost:8000/v1`. It covers text, streaming and tool calls, not images. Your app runs the tools, never the gateway. If OCR returns `"complete": false`, some text is missing: raise the model's max output.

### Instructions and JSON

**Chat:** put instructions in a `system` message. For JSON, add OpenAI's `response_format`.

**Image to text:** each page's `source` says whether its text came from the `file` or the `model`. To always use the model, send `read_as_image=true`. That also happens when you send `prompt` or `json_schema`, or when an admin has changed the task's prompt. For a set format, send `prompt` to say what you want, and `json_schema` to fix the shape of the answer. A prompt alone is not enough for an app, because models often add extra text around the JSON.

```bash
curl http://localhost:8000/v1/ocr -H "Authorization: Bearer $KEY" -F file=@invoice.pdf \
  -F prompt="Extract the invoice details. Leave GST and totals out of items." \
  -F json_schema='{"type":"object","properties":{"invoice_number":{"type":"string"},"total":{"type":"number"}},"required":["invoice_number","total"]}'
```

Each page's answer is in `pages[].data`. It is `null` if the model did not return valid JSON, for example because it hit its output limit. A PDF gives one answer per page, so your app combines them. The schema fixes the shape, not the facts: check important values.

### Choosing a model

`GET /v1/models` lists what an API key can use now. Put one of those ids in `model`:

- **A task**, `chat` or `coding`. An admin picks the model behind it and can change it without touching your app.
- **A model name**, such as `qwen3:8b`. An admin allows these for each key under **Access**. The task's system prompt is not added.

```bash
curl http://localhost:8000/v1/models -H "Authorization: Bearer $KEY"
```

Leave `model` out to use the key's first task. A name the key cannot use returns 404. If two servers have the same model, use `server name/model name`.

## Use it with coding tools

1. Under **Endpoints**, choose a model for the **Coding** task. Set its context length to 16,384 or more, and allow more max output. Ollama silently drops the start of longer prompts.
2. Under **Access**, create an API key that can use **Coding**.
3. Point the tool at `http://localhost:8000/v1` with the model name `coding`.

Aider, in PowerShell:

```powershell
$env:OPENAI_API_BASE = "http://localhost:8000/v1"
$env:OPENAI_API_KEY = "your key"
aider --model openai/coding
```

OpenCode, in the project's `opencode.json`, with the key in the `SWITCHYARD_API_KEY` environment variable:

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

Tested with Aider 0.86.2 and OpenCode 1.19.6. Claude Code is not supported, because it needs Anthropic's API format. `tool_choice` accepts only `auto` and `none`.

## Opening it to other computers

### Behind nginx

`./install.sh --port 8003 --nginx 1111` does this for you, also on an existing installation. To do it by hand:

1. In `.env`, set `BIND_ADDRESS=127.0.0.1`, `PORT=8003` and `FORWARDED_ALLOW_IPS=*`, then run `docker compose up -d`.
2. Copy [scripts/nginx.conf](scripts/nginx.conf) to nginx's `conf.d` folder as `switchyard.conf`. Replace `LISTEN_PORT` with `1111` and `APP_PORT` with `8003`.
3. Run `sudo nginx -t && sudo nginx -s reload`, and allow the port in the server's firewall.

Keep the file's buffering and timeout lines. Without them, chat answers arrive all at once and slow models are cut off after a minute.

Switchyard needs its own port or domain name. It does not work under a path such as `/switchyard`.

Plain `http://` does not encrypt passwords, keys or files. On a network you do not fully trust, add a domain name and an HTTPS certificate to nginx, then set `COOKIE_SECURE=true`.

### Without a proxy

Set `BIND_ADDRESS=0.0.0.0` in `.env` for a trusted private network. Beyond that, put it behind HTTPS first and set `COOKIE_SECURE=true`. Ollama itself can stay closed to the network.

## Know the limits

- "Requests at once" is counted separately in the API and in each worker. Rate limits and the sign-in lockout live in memory, so run one `api` container.
- Agents only have two read-only example tools. High-risk tools are blocked until approvals exist.
- A run that is interrupted is marked failed and not retried, because its tools may already have acted.
- SharePoint triggers, approvals and email are not built yet.
- Agent runs store their input, steps and result until the retention period ends. Request logs never store content.
- Back up the `switchyard_db` volume and `ENCRYPTION_KEY`.

## Develop

```bash
cd backend && uv sync && uv run pytest
cd frontend && npm install && npm run dev      # proxies to the backend on port 8000
```

See `CLAUDE.md` for the layout and rules. Claude Code picks up the subagents and skills in `.claude/`.
