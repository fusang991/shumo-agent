from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def resolve_python_command() -> list[str]:
    executable = Path(sys.executable)
    if "envs" in executable.parts and executable.name.lower() == "python.exe":
        return [str(executable)]
    return ["conda", "run", "-n", "pytorch", "python"]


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
