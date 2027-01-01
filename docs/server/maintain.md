# Back up, update, remove

## Back up

Your chats, accounts and settings are stored inside Docker, not in the folder. To make a backup, run both commands in the Switchyard folder:

```
docker compose exec db sh -c "pg_dump -U gateway gateway > /tmp/backup.sql"
```

```
docker compose cp db:/tmp/backup.sql backup.sql
```

Keep `backup.sql` and `.env` somewhere safe. Both are private. Restoring a backup needs someone technical. Without the `ENCRYPTION_KEY` in `.env`, saved server keys cannot be read again.

## Update

Make a backup first. Your chats, accounts and password stay.

**Installed with the one command?** Run [the same command](../install/server.md) again.

**Installed from a ZIP file?**

1. Download and unzip the new version, as in [Step 2](../install/computer.md#step-2-download-switchyard).
2. Copy the `.env` file from the old folder to the new one. If you cannot see it: on Windows, choose **View > Show > Hidden items**. On a Mac, press Command+Shift+Period.
3. Open a command window in the new folder and run `docker compose up -d --build`.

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
