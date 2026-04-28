from pathlib import Path

from freeecode import ask


project_root = Path(__file__).resolve().parents[1]

print(ask("只回复 OK", cwd=project_root, timeout=180))
