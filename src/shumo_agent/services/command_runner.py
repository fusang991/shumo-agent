from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def resolve_python_command() -> list[str]:
    executable = Path(sys.executable)
    if executable.name.lower() in {"python", "python.exe"} and (
        ".venv" in executable.parts or "envs" in executable.parts
    ):
        return [str(executable)]
    return ["uv", "run", "python"]


def run_command(
    command: list[str],
    cwd: str | Path,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        command,
        cwd=str(cwd),
        env=merged_env,
        text=True,
        capture_output=True,
        check=False,
    )
