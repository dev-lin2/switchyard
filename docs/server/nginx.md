# nginx and HTTPS

nginx lets other computers reach Switchyard, while Switchyard's own port stays closed.

The installer sets it up for you, also on an existing installation. In the Switchyard folder:

```bash
./install.sh --port 8003 --nginx 1111
```

## Set it up by hand

1. In `.env`, set `BIND_ADDRESS=127.0.0.1`, `PORT=8003` and `FORWARDED_ALLOW_IPS=*`, then run `docker compose up -d`.
2. Copy [nginx.conf](https://github.com/dev-lin2/switchyard/blob/main/scripts/nginx.conf) to nginx's `conf.d` folder as `switchyard.conf`. Replace `LISTEN_PORT` with `1111` and `APP_PORT` with `8003`.
3. Run `sudo nginx -t && sudo nginx -s reload`, and allow the port in the server's firewall.

Keep the file's buffering and timeout lines. Without them, chat answers arrive all at once, and slow models are cut off after a minute.

Switchyard needs its own port or domain name. It does not work under a path such as `/switchyard`.

## Add HTTPS

Plain `http://` does not encrypt passwords, keys or files. On a network you do not fully trust:

1. Point a domain name at the server.
2. Add a certificate for it to nginx.
3. Set `COOKIE_SECURE=true` in `.env` and run `docker compose up -d`. Sign-in then works only over HTTPS.

The installer replaces its own `switchyard.conf` when you run it with `--nginx`. Put your HTTPS settings in a separate file, and update without `--nginx`.

## Without a proxy

Set `BIND_ADDRESS=0.0.0.0` in `.env` and run `docker compose up -d`. Do this only on a trusted private network. Ollama itself can stay closed to the network.
