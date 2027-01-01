#!/usr/bin/env bash
# Installs Switchyard behind nginx and checks it. Only for a throwaway Linux machine: GitHub runs it on every push.
set -euo pipefail
cd "$(dirname "$0")/.."
[ ! -f .env ] || { echo "Switchyard is already installed here. Use a throwaway machine."; exit 1; }

check() { if "${@:2}"; then echo "ok: $1"; else echo "FAILED: $1"; exit 1; fi; }
status() { curl -s -o /dev/null -w '%{http_code}' -H 'X-Requested-With: test' "$@"; }
sign_in() { status -c /tmp/cookies -H 'Content-Type: application/json' -d "{\"email\":\"admin@example.com\",\"password\":\"$1\"}" "$site/api/auth/login"; }

site=http://127.0.0.1:1111
./install.sh --email admin@example.com --port 8003 --nginx 1111 --no-models --yes
password=$(sed -n 's/^ADMIN_PASSWORD=//p' .env)

check "the website opens through nginx" [ "$(status $site/)" = 200 ]
check "sign-in works through nginx" [ "$(sign_in "$password")" = 200 ]
check "the session is kept" [ "$(status -b /tmp/cookies $site/api/auth/me)" = 200 ]
check "settings are private" [ "$(stat -c %a .env)" = 600 ]
check "Switchyard itself is closed to other computers" [ "$(docker compose port api 8000)" = 127.0.0.1:8003 ]
check "the server can reach Ollama" grep -q '^\[' <<<"$(curl -s -b /tmp/cookies $site/api/providers/1/installed-models)"
head -c 5000000 /dev/zero >/tmp/big.png
check "nginx lets large files through" [ "$(status -b /tmp/cookies -F file=@/tmp/big.png $site/api/image-to-text)" != 413 ]

# Five wrong passwords lock out that visitor only, so Switchyard must see each visitor's own address.
for _ in 1 2 3 4 5; do sign_in wrong >/dev/null; done
check "repeated wrong passwords are stopped" [ "$(sign_in wrong)" = 429 ]
own=$(hostname -I | awk '{print $1}')
check "another visitor is not locked out" [ "$(site=http://$own:1111 sign_in "$password")" = 200 ]
check "a made-up address does not help" [ "$(status -H 'X-Forwarded-For: 9.9.9.9' -H 'Content-Type: application/json' -d '{"email":"admin@example.com","password":"wrong"}' $site/api/auth/login)" = 429 ]

before=$(grep -v '^PORT=' .env | sort)
./install.sh --port 8004 --nginx 1112 --no-models
site=http://127.0.0.1:1112
check "running it again keeps every setting" [ "$(grep -v '^PORT=' .env | sort)" = "$before" ]
check "running it again can change the ports" [ "$(status $site/health)" = 200 ]
check "the account is still there" [ "$(sign_in "$password")" = 200 ]
check "a used port is refused" [ "$(./install.sh --port 1112 2>&1 | grep -c 'already used')" = 1 ]
