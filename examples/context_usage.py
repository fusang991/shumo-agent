from pathlib import Path

from freeecode import context_usage

project_root = Path(__file__).resolve().parents[1]

print(context_usage(cwd=project_root, timeout=60))
