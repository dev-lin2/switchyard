#!/usr/bin/env bash
# Installs or updates Switchyard on a Mac or Linux server. Safe to run again: it keeps your data and settings.
#
#   ./install.sh --email you@example.com --port 8003 --nginx 1111
#
# Works with the old Bash 3.2 that comes with macOS.
set -euo pipefail

REPO=dev-lin2/switchyard
PATH="$PATH:/usr/local/bin:/opt/homebrew/bin:/usr/sbin:/sbin"

say() { printf '\n==> %s\n' "$*"; }
warn() { printf 'Note: %s\n' "$*" >&2; }
die() { printf '\nStopped: %s\n' "$*" >&2; exit 1; }
has() { command -v "$1" >/dev/null 2>&1; }
docker_() { $DOCKER_SUDO docker "$@" </dev/null; }
port_open() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
answers() { curl -fsS -m 5 -o /dev/null "$1" 2>/dev/null; }
get_env() { sed -n "s/^$1=//p" .env | tail -n 1; }
set_env() {
  local rest
  rest=$(grep -v "^$1=" .env || true)
  printf '%s\n%s=%s\n' "$rest" "$1" "$2" >.env  # Written in place, so the file stays private.
}

usage() {
  cat <<'TEXT'
Usage: install.sh [options]

  --email EMAIL        Email for the first admin. Asked for if left out.
  --port PORT          Port Switchyard runs on, open to this computer only. Default: 8000
  --nginx PORT         Also set up nginx to serve it to other computers on this port
  --ollama WHERE       auto (default), host, docker, or the address of an Ollama server
  --chat-model NAME    Default: llama3.2:3b
  --no-models          Do not download the AI models
  --dir FOLDER         Where to install when downloading. Default: ~/switchyard
  --yes                Install Docker without asking, if it is missing (Linux)
TEXT
}

ask_yes() {
  [ "$YES" = 1 ] && return 0
  local answer=""
  { printf '%s [y/N] ' "$1" >/dev/tty && read -r answer </dev/tty; } 2>/dev/null || return 1
  case "$answer" in [Yy]*) return 0 ;; *) return 1 ;; esac
}

check_port() {
  case "$2" in '' | *[!0-9]*) die "$1 needs a port number." ;; esac
  [ "$2" -ge 1 ] && [ "$2" -le 65535 ] || die "$1 must be between 1 and 65535."
}

find_docker() {
  DOCKER_SUDO=""
  if ! has docker; then
    [ "$OS" = Linux ] || die "Install Docker Desktop from https://www.docker.com/products/docker-desktop, open it, then run this again."
    ask_yes "Docker is missing. Install it with Docker's own script from get.docker.com?" ||
      die "Install Docker first (https://docs.docker.com/engine/install), or run this again with --yes."
    say "Installing Docker"
    curl -fsSL https://get.docker.com -o /tmp/get-docker.$$ && $SUDO sh /tmp/get-docker.$$ </dev/null
    rm -f /tmp/get-docker.$$
  fi
  if ! docker info >/dev/null 2>&1; then
    if [ "$OS" = Linux ] && [ -n "$SUDO" ] && $SUDO docker info >/dev/null; then
      DOCKER_SUDO=$SUDO
    else
      die "Docker is installed but not running. Start it, then run this again."
    fi
  fi
  docker_ compose version >/dev/null 2>&1 || die "Docker Compose is missing. Install the 'docker-compose-plugin' package."
}

# Uses the folder this script is in. When piped from the internet, downloads the project first.
find_project() {
  local here=""
  [ -f "${BASH_SOURCE[0]:-}" ] && here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
  if [ -n "$here" ] && [ -f "$here/scripts/init_env.py" ]; then
    cd "$here"
    return
  fi
  say "Downloading Switchyard to $DIR"
  if [ -d "$DIR/.git" ]; then
    git -C "$DIR" pull --ff-only
  else
    if [ -n "$(ls -A "$DIR" 2>/dev/null)" ] && [ ! -f "$DIR/scripts/init_env.py" ]; then
      die "$DIR already holds something else. Choose another folder with --dir."
    fi
    mkdir -p "$DIR"
    curl -fsSL "https://github.com/$REPO/archive/refs/heads/main.tar.gz" | tar -xz --strip-components=1 -C "$DIR"
  fi
  cd "$DIR"
}

start_mac_ollama() {
  if ! has ollama && ! [ -d /Applications/Ollama.app ]; then
    has brew || die "Install Ollama from https://ollama.com/download, open it, then run this again."
    say "Installing Ollama"
    brew install ollama
  fi
  open -a Ollama 2>/dev/null || brew services start ollama >/dev/null
  for _ in $(seq 1 30); do answers http://127.0.0.1:11434/api/version && return; sleep 1; done
  die "Ollama did not start. Open it, then run this again."
}

# On a Mac, Docker cannot use the graphics chip, so Ollama runs outside it. On Linux it can run inside.
choose_ollama() {
  if [ "$OLLAMA" = auto ]; then
    if [ "$OS" = Darwin ]; then
      OLLAMA=host
    elif ! answers http://127.0.0.1:11434/api/version; then
      OLLAMA=docker
    elif docker_ run --rm --add-host host.docker.internal:host-gateway python:3.13-slim python -c \
      "import urllib.request as u; u.urlopen('http://host.docker.internal:11434/api/version', timeout=5)" >/dev/null 2>&1; then
      OLLAMA=host
    else
      warn "This server's Ollama only accepts requests from the server itself, so Docker cannot reach it. Switchyard will run its own."
      OLLAMA=docker
    fi
  fi
  if [ "$OLLAMA" = host ] && [ "$OS" = Darwin ] && ! answers http://127.0.0.1:11434/api/version; then start_mac_ollama; fi
}

save_ollama() {
  case "$OLLAMA" in
    docker)
      set_env OLLAMA_BASE_URL http://ollama:11434
      set_env COMPOSE_PROFILES ollama
      if has nvidia-smi && nvidia-smi >/dev/null 2>&1; then
        case "$(docker_ info --format '{{json .Runtimes}}')" in
          *nvidia*) set_env COMPOSE_FILE docker-compose.yml:docker-compose.gpu.yml ;;
          *) warn "To use the NVIDIA card, install NVIDIA's Container Toolkit, then add COMPOSE_FILE=docker-compose.yml:docker-compose.gpu.yml to .env and run this again." ;;
        esac
      fi
      ;;
    http*) set_env OLLAMA_BASE_URL "$OLLAMA" ;;
  esac
}

create_settings() {
  # A new database password would not open an old database.
  if docker_ volume inspect "${COMPOSE_PROJECT_NAME:-switchyard}_db" >/dev/null 2>&1; then
    die "This computer already has Switchyard data, but $PWD has no .env file. Copy .env here from the old folder, then run this again."
  fi
  if [ -z "$EMAIL" ]; then
    { printf 'Your email address, to sign in with: ' >/dev/tty && read -r EMAIL </dev/tty; } 2>/dev/null ||
      die "Add --email you@example.com"
  fi
  case "$EMAIL" in *[!A-Za-z0-9@._+-]* | *@*@* | @* | *@) die "'$EMAIL' is not an email address." ;; *@*.*) ;; *) die "'$EMAIL' is not an email address." ;; esac
  choose_ollama
  say "Creating settings and passwords"
  docker_ run --rm --user "$(id -u):$(id -g)" -v "$PWD:/app" -w /app python:3.13-slim \
    python scripts/init_env.py "$EMAIL" "$CHAT_MODEL" >/dev/null
  NEW=1
  trap 'warn "Setup did not finish. Fix the problem above and run this again. Your settings and password are in $PWD/.env"' EXIT
  save_ollama
}

start_app() {
  say "Building and starting. The first time takes a few minutes"
  docker_ compose up -d --build --quiet-pull api worker  # Not Ollama yet: it is a very large download.
  for _ in $(seq 1 90); do answers "http://127.0.0.1:$PORT/health" && return; sleep 1; done
  docker_ compose ps -a
  docker_ compose logs --tail 30 migrate api
  die "Switchyard did not start. The lines above say why."
}

start_ollama() {
  [ "$(get_env COMPOSE_PROFILES)" = ollama ] || return 0
  say "Starting Ollama. The first time it downloads several GB. You can already sign in"
  docker_ compose up -d --quiet-pull ollama || { warn "Ollama did not start. Run this again later."; return 1; }
}

download_models() {
  local base model
  base=$(get_env OLLAMA_BASE_URL)
  for model in "$CHAT_MODEL" glm-ocr; do
    say "Downloading the model $model"
    case "$base" in
      http://ollama:11434) docker_ compose exec -T ollama ollama pull "$model" ;;
      *)
        base=${base/host.docker.internal/127.0.0.1}
        curl -fsS "$base/api/pull" -d "{\"model\":\"$model\",\"stream\":false}"
        echo
        ;;
    esac || warn "Could not download $model. Everything else works. Try again later with: ollama pull $model"
  done
}

nginx_file() {
  local config folder
  config=$($NGINX_SUDO nginx -T 2>/dev/null || true)
  for folder in conf.d http.d servers; do
    # Only a folder that nginx really reads.
    folder=$(printf '%s\n' "$config" | sed -n "s|^[[:space:]]*include[[:space:]]*\(.*$folder\)/\*.*|\1|p" | head -n 1)
    [ -n "$folder" ] || continue
    case "$folder" in /*) ;; *) folder=$(dirname "$(nginx -V 2>&1 | sed -n 's/.*--conf-path=\([^ ]*\).*/\1/p')")/$folder ;; esac
    echo "$folder/switchyard.conf"
    return
  done
}

find_nginx() {
  has nginx || die "nginx is not installed. Install it first, or leave out --nginx."
  NGINX_SUDO=$SUDO
  [ "$OS" = Darwin ] && NGINX_SUDO=""  # Homebrew's nginx belongs to you.
  $NGINX_SUDO nginx -t 2>/dev/null || die "nginx already has a problem in its settings. Run 'nginx -t' to see it, fix it, then try again."
  NGINX_FILE=$(nginx_file)
  [ -n "$NGINX_FILE" ] || die "Could not find where nginx keeps its sites. To add it by hand, see docs/server/nginx.md."
  if [ -f "$NGINX_FILE" ] && ! grep -q "Made by Switchyard" "$NGINX_FILE"; then
    die "$NGINX_FILE exists and was not made by this script. Rename it first."
  fi
  if port_open "$NGINX_PORT" && ! grep -q "listen $NGINX_PORT;" "$NGINX_FILE" 2>/dev/null; then
    die "Port $NGINX_PORT is already used by another program. Choose another one."
  fi
}

set_up_nginx() {
  say "Setting up nginx on port $NGINX_PORT"
  local old=""
  [ -f "$NGINX_FILE" ] && old=$(cat "$NGINX_FILE")
  sed -e "s/LISTEN_PORT/$NGINX_PORT/" -e "s/APP_PORT/$PORT/" scripts/nginx.conf | $NGINX_SUDO tee "$NGINX_FILE" >/dev/null
  if ! $NGINX_SUDO nginx -t 2>/tmp/nginx-check.$$; then
    cat /tmp/nginx-check.$$ >&2
    rm -f /tmp/nginx-check.$$
    if [ -n "$old" ]; then printf '%s\n' "$old" | $NGINX_SUDO tee "$NGINX_FILE" >/dev/null; else $NGINX_SUDO rm -f "$NGINX_FILE"; fi
    die "nginx did not accept the new site, so it was removed again. Your other sites are unchanged."
  fi
  rm -f /tmp/nginx-check.$$
  $NGINX_SUDO nginx -s reload 2>/dev/null ||
    if [ "$OS" = Darwin ]; then brew services start nginx; elif has systemctl && [ -d /run/systemd/system ]; then $SUDO systemctl start nginx; else $SUDO nginx; fi
  for _ in $(seq 1 10); do answers "http://127.0.0.1:$NGINX_PORT/health" && return; sleep 1; done
  warn "nginx is set up but cannot reach Switchyard yet. On Red Hat, Rocky and Alma, run: sudo setsebool -P httpd_can_network_connect 1"
}

address() {
  local ip=""
  if [ "$OS" = Darwin ]; then ip=$(ipconfig getifaddr en0 || ipconfig getifaddr en1 || true); else ip=$(hostname -I 2>/dev/null | awk '{print $1}' || true); fi
  echo "${ip:-this-server}"
}

main() {
  EMAIL="" PORT="" NGINX_PORT="" OLLAMA=auto CHAT_MODEL=llama3.2:3b MODELS=1 DIR="$HOME/switchyard" YES=0 NEW=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --no-models) MODELS=0 ;;
      --yes) YES=1 ;;
      -h | --help) usage; exit 0 ;;
      --email | --port | --nginx | --ollama | --chat-model | --dir)
        [ $# -ge 2 ] || die "$1 needs a value."
        case "$1" in
          --email) EMAIL=$2 ;; --port) PORT=$2 ;; --nginx) NGINX_PORT=$2 ;;
          --ollama) OLLAMA=$2 ;; --chat-model) CHAT_MODEL=$2 ;; --dir) DIR=$2 ;;
        esac
        shift ;;
      *) usage; die "Unknown option: $1" ;;
    esac
    shift
  done
  [ -z "$PORT" ] || check_port --port "$PORT"
  [ -z "$NGINX_PORT" ] || check_port --nginx "$NGINX_PORT"
  case "$CHAT_MODEL" in '' | *[!A-Za-z0-9._:/-]*) die "'$CHAT_MODEL' is not a model name." ;; esac
  case "$OLLAMA" in
    auto | host | docker | http://?* | https://?*) ;;
    *) die "--ollama must be auto, host, docker or an address such as http://192.168.1.20:11434" ;;
  esac

  OS=$(uname -s)
  case "$OS" in Linux | Darwin) ;; *) die "This script is for Mac and Linux. On Windows, follow docs/install/computer.md." ;; esac
  has curl || die "Install curl first."
  SUDO=""
  if [ "$(id -u)" != 0 ] && has sudo; then SUDO=sudo; fi

  find_docker
  [ -z "$NGINX_PORT" ] || find_nginx
  find_project

  local old_port=""
  if [ -f .env ]; then old_port=$(get_env PORT); fi
  PORT=${PORT:-${old_port:-8000}}
  [ "$PORT" != "$NGINX_PORT" ] || die "--port and --nginx need different ports. People use the nginx one."
  if port_open "$PORT" && ! { [ "$PORT" = "$old_port" ] && [ -n "$(docker_ compose ps -q api)" ]; }; then
    die "Port $PORT is already used by another program. Choose another one with --port."
  fi

  if [ -f .env ]; then say "Keeping the settings in $PWD/.env"; else create_settings; fi
  set_env PORT "$PORT"
  if [ -n "$NGINX_PORT" ]; then
    set_env BIND_ADDRESS 127.0.0.1
    set_env FORWARDED_ALLOW_IPS '*'
  fi
  start_app
  [ -z "$NGINX_PORT" ] || set_up_nginx
  trap - EXIT

  local url="http://localhost:$PORT"
  [ -z "$NGINX_PORT" ] || url="http://$(address):$NGINX_PORT"
  say "Switchyard is running at $url"
  if [ "$NEW" = 1 ]; then
    printf 'Email:    %s\nPassword: %s\n' "$EMAIL" "$(get_env ADMIN_PASSWORD)"
    echo "Save the password now. Also keep a copy of $PWD/.env somewhere safe and private."
  fi
  if [ -n "$NGINX_PORT" ]; then
    echo "If other computers cannot open it, allow port $NGINX_PORT in the server's firewall."
    warn "http:// does not encrypt passwords. Use it only on a network you trust, and add HTTPS before opening it to the internet."
  fi
  if start_ollama && [ "$NEW" = 1 ] && [ "$MODELS" = 1 ]; then download_models; fi
  say "Done. Open $url"
}

main "$@"
