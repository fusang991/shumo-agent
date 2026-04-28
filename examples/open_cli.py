from pathlib import Path

from freeecode import open_cli


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[1]
    raise SystemExit(open_cli(cwd=project_root))
