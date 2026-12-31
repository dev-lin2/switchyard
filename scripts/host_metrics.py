# /// script
# requires-python = ">=3.10"
# dependencies = ["psutil"]
# ///
"""Reports this machine's CPU, RAM and disk to the gateway every 30 seconds.

Run it on the machine that hosts Docker, not in a container:  uv run scripts/host_metrics.py
"""
import json
import os
import platform
import time
import urllib.request
from pathlib import Path

import psutil

env = dict(
    line.split("=", 1)
    for line in (Path(__file__).resolve().parent.parent / ".env").read_text().splitlines()
    if "=" in line and not line.startswith("#")
)
url = os.environ.get("GATEWAY_URL", f"http://127.0.0.1:{env.get('PORT', '8000')}") + "/api/host-metrics"
headers = {"Authorization": f"Bearer {env['HOST_METRICS_TOKEN']}", "Content-Type": "application/json"}
# On macOS, "/" is a small read-only volume. Free space is shared, so total minus free is the real use.
disk_path = "/System/Volumes/Data" if platform.system() == "Darwin" else "/"

while True:
    cpu = psutil.cpu_percent(interval=1)
    ram, disk = psutil.virtual_memory(), psutil.disk_usage(disk_path)
    body = {
        "hostname": platform.node(),
        "cpu_percent": cpu,
        "ram_used_bytes": ram.total - ram.available,
        "ram_total_bytes": ram.total,
        "disk_used_bytes": disk.total - disk.free,
        "disk_total_bytes": disk.total,
    }
    try:
        urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), headers), timeout=10).close()
    except OSError as exc:
        print(f"Could not send metrics: {exc}", flush=True)
    time.sleep(29)
