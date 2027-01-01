# Install on a server

One command installs everything on a Mac or a Linux server, and prints your password. Change the email address first:

```bash
curl -fsSL https://raw.githubusercontent.com/dev-lin2/switchyard/main/install.sh | bash -s -- --email you@example.com --port 8003 --nginx 1111
```

People then open `http://server-ip:1111`. Port 8003 stays closed to other computers.

**Save the password it shows.** You can sign in before the AI models finish downloading, but chat does not answer until they do.

## Before you run it

- **Linux:** install nginx if you use `--nginx`. The script offers to install Docker if it is missing.
- **Mac:** install [Docker Desktop](https://www.docker.com/products/docker-desktop) and open it. For `--nginx`, run `brew install nginx`. Turn off automatic sleep, or the server stops answering.
- **Windows:** this command does not support it. Follow [Install on your computer](./computer.md).

To read the script first, open [install.sh](https://github.com/dev-lin2/switchyard/blob/main/install.sh).

## Options

| Option | What it does |
|---|---|
| `--email` | Email of the first admin. Asked for if left out |
| `--port` | Port Switchyard runs on, open to this computer only. Normally 8000 |
| `--nginx` | Also sets up nginx, so other computers can use it on this port |
| `--chat-model` | The first chat model, such as `qwen3:14b`. Normally `llama3.2:3b` |
| `--no-models` | Does not download the AI models |
| `--ollama` | `auto`, `host`, `docker`, or another computer's address, such as `http://192.168.1.20:11434` |
| `--dir` | Where to install. Normally `~/switchyard` |
| `--yes` | Installs Docker on Linux without asking |

On a Mac, Ollama runs outside Docker, so it can use the graphics chip. On Linux it runs in Docker, unless the server already has one that Docker can reach.

## Check that it works

1. Open the address from another computer and sign in. If it does not open, allow the nginx port in the server's firewall.
2. Send a chat message.
3. While it answers, see where the model runs with `ollama ps`. If Ollama runs in Docker, use `docker compose exec ollama ollama ps` in the install folder. `100% GPU` is fastest. If it mentions CPU, the model does not fully fit on the graphics chip.

> [!WARNING]
> `http://` does not encrypt passwords or files. Use it only on a network you trust, and [add HTTPS](../server/nginx.md#add-https) before opening it to the internet.

## Install by hand

You need Docker, and Ollama running on the same computer. In the project folder:

```bash
ollama pull glm-ocr
python3 scripts/init_env.py you@example.com     # prints your admin password
docker compose up -d --build
```

Open http://localhost:8000 and sign in. Image to text works right away. For chat, [add a model](../models/add.md).

To show the computer's memory and disk on the Overview page, keep this running outside Docker. It needs [uv](https://docs.astral.sh/uv/):

```bash
uv run scripts/host_metrics.py
```
