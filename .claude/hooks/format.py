"""Formats a Python file in backend/ right after Claude Code edits it."""
import json
import subprocess
import sys
from pathlib import Path

path = Path(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))
backend = Path(__file__).resolve().parents[2] / "backend"
if path.suffix == ".py" and path.is_relative_to(backend):
    subprocess.run(["uv", "run", "ruff", "format", "-q", str(path)], cwd=backend, check=False)
