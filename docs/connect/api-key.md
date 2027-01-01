---
pageClass: uses-address
---

# Create an API key

An app needs a key to use Switchyard. People who only use the website do not.

1. As an admin, click **Access**, then **Create API key**.
2. Name it after the app and the person, such as `Chatbox, Mei`.
3. Tick what it may use:
   - **Tasks**, such as **General chat** or **Coding**. You choose the model behind each one under **Endpoints**, and can change it later.
   - **Models it can call by name**, if the app should pick the model itself.
4. Click **Create API key** and copy the key. It is shown only once.

Use one key for each app and person. You can then see who used what in **Request logs**, and turn one off without affecting the rest.

> [!WARNING]
> Anyone with the key can use your models. Never put it in a chat, email or public code. If it leaks, click **Revoke** and create a new one.

## What to enter in the app

| The app asks for | Enter |
|---|---|
| API type or provider | OpenAI compatible |
| Base URL | `http://localhost:8000/v1` |
| API key | The key you copied |
| Model | `chat`, `coding`, or the exact name of a model you ticked |

Some apps add `/v1` themselves. If you get "not found", try the address without it.

If the address above starts with `localhost`, it works only on this computer. From another one, use the server's own address.

> [!NOTE]
> If the app runs in Docker on the same computer as Switchyard, `localhost` means the app's own container. Use `host.docker.internal` instead.
