# Install and use Switchyard

This guide is for everyone. You do not need to know how to code. You will copy and paste a few commands.

Switchyard is a private AI website that runs on your own computer. You can chat with AI models, and turn scans and pictures into text. With the setup below, your chats and files stay on your computer.

**Time needed:** 30 to 60 minutes. Most of it is waiting for downloads.

**Comfortable with a command window on a Mac or Linux server?** The one-command setup in [README.md](README.md#start) is quicker.

## What you need

- A Windows 10 or 11 PC, or a Mac
- 16 GB of memory or more
- 20 GB of free disk space
- An internet connection for the setup

An ordinary laptop works, but answers come slowly. A computer with a good graphics card is much faster.

## Install it

### Step 1. Install two free programs

1. **Docker Desktop** runs Switchyard. Download it from https://www.docker.com/products/docker-desktop and install it with the suggested options. Restart the computer if it asks. Then open it and wait until it says the engine is running. Larger companies need a paid Docker plan, so check its terms if this is for work.
2. **Ollama** runs the AI models. Download it from https://ollama.com/download, install it and open it once.

### Step 2. Download Switchyard

1. Go to https://github.com/dev-lin2/switchyard
2. Click the green **Code** button, then **Download ZIP**.
3. Unzip the file. Move the `switchyard-main` folder somewhere you will keep it, such as Documents.

### Step 3. Open a command window in that folder

- **Windows:** open the `switchyard-main` folder, so that you can see `README.md` in it. Click the address bar at the top, type `powershell` and press Enter.
- **Mac:** in Finder, right-click the `switchyard-main` folder and choose **New Terminal at Folder**. On some Macs it is under **Services**.

Keep this window open. For each command below, copy it, paste it in the window and press Enter. Wait for it to finish before the next one.

### Step 4. Download the AI models

The first is for chat (2 GB). The second reads scans and pictures (about 3 GB).

```
ollama pull llama3.2:3b
```

```
ollama pull glm-ocr
```

### Step 5. Create your settings and password

Change `you@example.com` to your own email address first. You will sign in with it.

```
docker run --rm -v "${PWD}:/app" -w /app python:3.13-slim python scripts/init_env.py you@example.com llama3.2:3b
```

At the end it shows your password. **Save it now, in a password manager if you have one.** It is not shown again, and there is no "forgot password" link.

This also creates a file called `.env` in the folder. It holds secret keys, so never share it. Some computers hide it.

### Step 6. Start Switchyard

```
docker compose up -d --build
```

The first time takes 5 to 15 minutes. When it finishes, open **http://localhost:8000** in your browser and sign in.

Tip: bookmark that address.

## Use it

### Chat

Click **Chat**, type a message and press Enter. Shift+Enter starts a new line.

- The first answer is slow, because the model has to load.
- **Stop** ends an answer early.
- The list at the top right switches between models.
- Other people who use your Switchyard cannot open your chats.
- Chats with no new messages for 90 days are deleted.

AI can be confidently wrong. Check anything important, especially numbers, names and dates.

### Image to text

Click **Image to text**, choose a PDF or picture, then click **Extract text**. PDFs made on a computer are usually instant. Scans and photos can take a few minutes for each page, and each page appears when it is ready. If the text looks wrong, tick **Read PDF pages as images** and try again. Keep the page open until it finishes.

Copy or download the text before you leave, because it is not saved. Compare it with the original before you rely on it.

### Give someone else an account

Click **Access**, then **People**, then **Add person**. Choose **Viewer** for people who only need the tools, and **Admin** for people who may change settings.

They must use the same computer. Opening Switchyard to other computers needs someone technical. See "Opening it to other computers" in [README.md](README.md).

### Add another model

1. Find one at https://ollama.com/library. Smaller is faster. On an ordinary laptop, stay under about 5 GB.
2. In a command window, type `ollama pull` and the model's name, such as `ollama pull qwen3:8b`.
3. In Switchyard, click **Endpoints**, then **Models**, then **Add model**. Choose the model from the list and save.

It then appears in the list on the Chat page.

## Every day

Switchyard starts by itself when Docker Desktop is running. Ollama must be running too. After restarting your computer, open both, wait a minute, then go to http://localhost:8000.

To stop or start it yourself, open a command window in the folder (Step 3):

```
docker compose stop
```

```
docker compose up -d
```

## If something goes wrong

| What you see | What to do |
|---|---|
| "docker" or "ollama" is not recognized, or not found | Close the command window and open it again. If that does not help, restart the computer. |
| "Cannot connect to the Docker daemon", or a message about the Docker engine | Open Docker Desktop, wait until it is running, then try again. |
| "no configuration file provided: not found" | The command window is in the wrong folder. Repeat Step 3. |
| "Run scripts/init_env.py first" | Do Step 5. |
| ".env already exists" | You have already done Step 5. Continue with Step 6. |
| The website does not open | Wait a minute. Check that Docker Desktop is running, then do Step 6 again. |
| "Cannot reach Ollama" | Open Ollama, wait a moment, then try again. |
| "model '...' not found" | Do Step 4 again. In **Endpoints**, check that the model's name is spelled exactly the same. |
| "Too many failed sign-ins" | Wait 15 minutes. |
| Very slow answers | Close other programs, use a smaller model, and do not chat while a file is being read. |

Still stuck? This shows what went wrong. Send the last lines to whoever helps you, but check them for private details first:

```
docker compose logs --tail 50
```

## Keep your data safe

Your chats, accounts and settings are stored inside Docker, not in the folder. To make a backup, run both commands:

```
docker compose exec db sh -c "pg_dump -U gateway gateway > /tmp/backup.sql"
```

```
docker compose cp db:/tmp/backup.sql backup.sql
```

Keep `backup.sql` and `.env` somewhere safe. Both are private. Restoring a backup needs someone technical.

## Update to a new version

1. Make a backup, as above.
2. Download and unzip the new version (Step 2).
3. Copy the `.env` file from the old folder to the new one. If you cannot see it: on Windows, choose **View > Show > Hidden items**. On a Mac, press Command+Shift+Period.
4. Open a command window in the new folder and do Step 6.

Your chats and accounts stay.

## Remove it

This stops Switchyard and keeps your data, in case you come back:

```
docker compose down
```

To also **delete all chats, accounts and settings for good**, use this instead. It cannot be undone:

```
docker compose down -v
```

You can then delete the folder and uninstall Docker Desktop and Ollama.
