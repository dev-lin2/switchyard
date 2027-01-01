![Switchyard](docs/images/banner.svg)

# Switchyard

[![Tests](https://github.com/dev-lin2/switchyard/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/dev-lin2/switchyard/actions/workflows/tests.yml)

One place to connect your apps to AI models, run agents, and see what is happening.

- **Chat** with your own models, privately for each person
- **Turn scans, pictures and PDFs into text**
- **Connect apps** through an OpenAI-style API, such as Chatbox, coding tools or your own code
- **Choose which model does what** in one place, without changing the apps

## Start

On a Mac or a Linux server, one command installs everything and prints your password:

```bash
curl -fsSL https://raw.githubusercontent.com/dev-lin2/switchyard/main/install.sh | bash -s -- --email you@example.com --port 8003 --nginx 1111
```

People then open `http://server-ip:1111`. Leave out `--nginx 1111` to use it only on this computer, at `http://localhost:8003`. To update, run the same command again.

A Mac needs Docker Desktop installed and open first, and both need nginx for `--nginx`. See [Install on a server](docs/install/server.md) for all options.

**On Windows, or new to this kind of software?** Follow [Install on your computer](docs/install/computer.md).

## Guide

Every Switchyard serves its own guide at `/guide`, and the API reference at `/docs`. You can also read the guide here:

- **Use it:** [Chat](docs/use/chat.md), [Image to text](docs/use/image-to-text.md), [People and accounts](docs/use/people.md)
- **Models:** [Add and choose models](docs/models/add.md), [Model settings](docs/models/settings.md)
- **Connect apps:** [API keys](docs/connect/api-key.md), [Chatbox](docs/connect/chatbox.md), [Coding tools](docs/connect/coding-tools.md), [Your own code](docs/connect/code.md), [Image to text by API](docs/connect/image-to-text.md)
- **Look after it:** [nginx and HTTPS](docs/server/nginx.md), [Back up, update, remove](docs/server/maintain.md), [Limits](docs/server/limits.md), [Fix problems](docs/server/problems.md)

## Develop

```bash
cd backend && uv sync && uv run pytest
cd frontend && npm install && npm run dev      # proxies to the backend on port 8000
cd docs && npm install && npm run dev          # the guide
```

See `CLAUDE.md` for the layout and rules. Claude Code picks up the subagents and skills in `.claude/`.
