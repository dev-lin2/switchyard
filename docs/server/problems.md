# Fix problems

| What you see | What to do |
|---|---|
| "docker" or "ollama" is not recognized, or not found | Close the command window and open it again. If that does not help, restart the computer. |
| "Cannot connect to the Docker daemon", or a message about the Docker engine | Open Docker Desktop, wait until it is running, then try again. |
| "no configuration file provided: not found" | The command window is in the wrong folder. Repeat [Step 3](../install/computer.md#step-3-open-a-command-window-in-that-folder). |
| "Run scripts/init_env.py first" | Do [Step 5](../install/computer.md#step-5-create-your-settings-and-password). |
| ".env already exists" | You have already done [Step 5](../install/computer.md#step-5-create-your-settings-and-password). Continue with [Step 6](../install/computer.md#step-6-start-switchyard). |
| The website does not open | Wait a minute. Check that Docker Desktop is running, then do [Step 6](../install/computer.md#step-6-start-switchyard) again. |
| "Cannot reach Ollama" | Open Ollama, wait a moment, then try again. |
| "model '...' not found" | Do [Step 4](../install/computer.md#step-4-download-the-ai-models) again. In **Endpoints**, check that the model's name is spelled exactly the same. |
| "Too many failed sign-ins" | Wait 15 minutes. |
| Very slow answers | Close other programs, use a smaller model, and do not chat while a file is being read. |
| Other computers cannot open it | Allow its port in the server's firewall. Without nginx, see [Without a proxy](./nginx.md#without-a-proxy). |
| An app gets "not found" for a model | Its API key may not use that model. See [Create an API key](../connect/api-key.md). |
| A coding tool prints JSON, or forgets what you said | Its prompt did not fit. Raise the model's [context length](../models/settings.md#context-length). |
| An answer stops halfway | Raise **Max output tokens** in the [model's settings](../models/settings.md). |
| Answers arrive all at once | Another proxy is holding them back. Use the lines in [our nginx file](./nginx.md). |

Still stuck? Run this in the Switchyard folder to see what went wrong. Send the last lines to whoever helps you, but check them for private details first:

```
docker compose logs --tail 50
```
