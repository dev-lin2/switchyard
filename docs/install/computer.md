# Install on your computer

For a Windows PC or a Mac that only you use. You do not need to know how to code. You will copy and paste a few commands.

**Time needed:** 30 to 60 minutes. Most of it is waiting for downloads.

Comfortable with a command window on a Mac or Linux? [The one-command setup](./server.md) is quicker.

## What you need

- A Windows 10 or 11 PC, or a Mac
- 16 GB of memory or more
- 20 GB of free disk space
- An internet connection for the setup

An ordinary laptop works, but answers come slowly. A computer with a good graphics card is much faster.

## Step 1. Install two free programs

1. **Docker Desktop** runs Switchyard. Download it from https://www.docker.com/products/docker-desktop and install it with the suggested options. Restart the computer if it asks. Then open it and wait until it says the engine is running. Larger companies need a paid Docker plan, so check its terms if this is for work.
2. **Ollama** runs the AI models. Download it from https://ollama.com/download, install it and open it once.

## Step 2. Download Switchyard

1. Go to https://github.com/dev-lin2/switchyard
2. Click the green **Code** button, then **Download ZIP**.
3. Unzip the file. Move the `switchyard-main` folder somewhere you will keep it, such as Documents.

## Step 3. Open a command window in that folder

- **Windows:** open the `switchyard-main` folder, so that you can see `README.md` in it. Click the address bar at the top, type `powershell` and press Enter.
- **Mac:** in Finder, right-click the `switchyard-main` folder and choose **New Terminal at Folder**. On some Macs it is under **Services**.

Keep this window open. For each command below, copy it, paste it in the window and press Enter. Wait for it to finish before the next one.

## Step 4. Download the AI models

The first is for chat (2 GB). The second reads scans and pictures (about 3 GB).

```
ollama pull llama3.2:3b
```

```
ollama pull glm-ocr
```

## Step 5. Create your settings and password

Change `you@example.com` to your own email address first. You will sign in with it.

```
docker run --rm -v "${PWD}:/app" -w /app python:3.13-slim python scripts/init_env.py you@example.com llama3.2:3b
```

At the end it shows your password. **Save it now, in a password manager if you have one.** It is not shown again, and there is no "forgot password" link.

This also creates a file called `.env` in the folder. It holds secret keys, so never share it. Some computers hide it.

## Step 6. Start Switchyard

```
docker compose up -d --build
```

The first time takes 5 to 15 minutes. When it finishes, open **http://localhost:8000** in your browser and sign in.

Tip: bookmark that address.

Next, try [Chat](../use/chat.md) or [Image to text](../use/image-to-text.md).

## Every day

Switchyard starts by itself when Docker Desktop is running. Ollama must be running too. After restarting your computer, open both, wait a minute, then go to http://localhost:8000.

To stop or start it yourself, open a command window in the folder ([Step 3](#step-3-open-a-command-window-in-that-folder)):

```
docker compose stop
```

```
docker compose up -d
```
