"""Creates .env with random secrets. Usage: python3 scripts/init_env.py you@example.com [chat-model]"""
import base64
import os
import secrets
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
target = root / ".env"
if len(sys.argv) < 2 or "@" not in sys.argv[1]:
    sys.exit(__doc__)
if target.exists():
    sys.exit(".env already exists. Nothing was changed.")

password = secrets.token_urlsafe(15)
values = {
    "POSTGRES_PASSWORD": secrets.token_hex(24),
    "ENCRYPTION_KEY": base64.urlsafe_b64encode(os.urandom(32)).decode(),
    "HOST_METRICS_TOKEN": secrets.token_hex(24),
    "ADMIN_EMAIL": sys.argv[1],
    "ADMIN_PASSWORD": password,
    "CHAT_MODEL": sys.argv[2] if len(sys.argv) > 2 else "",
}
lines = []
for line in (root / ".env.example").read_text().splitlines():
    key = line.split("=", 1)[0]
    lines.append(f"{key}={values[key]}" if key in values else line)
with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
    f.write("\n".join(lines) + "\n")
print(f"Created .env\nSign in with {sys.argv[1]} and password: {password}")
