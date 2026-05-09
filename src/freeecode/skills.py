from __future__ import annotations

import json
import os
import shutil
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MANAGED_MARKER = ".freeecode-managed.json"
IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "outputs",
    "logs",
}

SkillConfig = bool | str | Path | Sequence[str | Path]


def sync_project_skills(
    cwd: str | Path | None,
    skills: SkillConfig = "auto",
    *,
    allow_unmanaged_overwrite: bool = False,
) -> list[Path]:
    """Mirror Freeecode root skills into Claude Code's native .claude/skills."""
    project_root = Path(cwd).resolve() if cwd else Path.cwd().resolve()
    source_roots = _resolve_skill_roots(project_root, skills)
    if not source_roots:
        return []

    destination_root = project_root / ".claude" / "skills"
    with _skill_sync_lock(project_root):
        _validate_source_roots(source_roots, destination_root)
        desired = _collect_source_skills(source_roots)
        if not desired:
            _remove_stale_managed_skills(destination_root, source_roots, desired)
            return []

        destination_root.mkdir(parents=True, exist_ok=True)
        synced: list[Path] = []
        for skill_name, source_dir in desired.items():
            destination_dir = destination_root / skill_name
            signature = _skill_signature(source_dir)
            marker = _read_marker(destination_dir)

            if destination_dir.exists() and marker is None and not allow_unmanaged_overwrite:
                raise RuntimeError(
                    f"Refusing to overwrite unmanaged Claude skill: {destination_dir}"
                )
            if marker and marker.get("signature") == signature:
                synced.append(destination_dir)
                continue

            if destination_dir.exists():
                shutil.rmtree(destination_dir)
            _copy_skill_dir(source_dir, destination_dir)
            _write_marker(
                destination_dir,
                {
                    "managed_by": "freeecode",
                    "source": _relative_or_absolute(source_dir, project_root),
                    "source_root": _relative_or_absolute(source_dir.parent, project_root),
                    "signature": signature,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            synced.append(destination_dir)

        _remove_stale_managed_skills(destination_root, source_roots, desired)
        return synced


class _skill_sync_lock:
    def __init__(self, project_root: Path, timeout_seconds: float = 60.0) -> None:
        self._lock_dir = project_root / ".claude"
        self._lock_path = self._lock_dir / ".freeecode-skills.lock"
        self._timeout_seconds = timeout_seconds
        self._fd: int | None = None

    def __enter__(self) -> None:
        self._lock_dir.mkdir(parents=True, exist_ok=True)
        start = time.monotonic()
        while True:
            try:
                self._fd = os.open(
                    self._lock_path,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                )
                os.write(self._fd, str(os.getpid()).encode("ascii"))
                return
            except FileExistsError:
                if time.monotonic() - start >= self._timeout_seconds:
                    raise RuntimeError(
                        f"Timed out waiting for Freeecode skill sync lock: {self._lock_path}"
                    )
                time.sleep(0.1)

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
        try:
            self._lock_path.unlink()
        except FileNotFoundError:
            pass


def _resolve_skill_roots(project_root: Path, skills: SkillConfig) -> list[Path]:
    if skills is False or skills is None:
        return []
    if skills is True or skills == "auto":
        discovered = _find_auto_skill_root(project_root)
        return [discovered] if discovered else []
    if isinstance(skills, (str, Path)):
        if isinstance(skills, str) and ";" in skills:
            return [
                _resolve_explicit_skill_root(project_root, item.strip())
                for item in skills.split(";")
                if item.strip()
            ]
        return [_resolve_explicit_skill_root(project_root, skills)]
    if not isinstance(skills, Sequence):
        raise TypeError("skills must be 'auto', False, a path, or a sequence of paths")
    return [_resolve_explicit_skill_root(project_root, item) for item in skills]


def _find_auto_skill_root(project_root: Path) -> Path | None:
    entries = [entry for entry in project_root.iterdir() if entry.is_dir()]
    for expected_name in ("skills", "skill"):
        for entry in entries:
            if entry.name.lower() == expected_name:
                return entry.resolve()
    return None


def _resolve_explicit_skill_root(project_root: Path, source: str | Path) -> Path:
    root = Path(source)
    if not root.is_absolute():
        root = project_root / root
    root = root.resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Freeecode skills directory does not exist: {root}")
    return root


def _validate_source_roots(source_roots: Sequence[Path], destination_root: Path) -> None:
    resolved_destination = destination_root.resolve()
    for source_root in source_roots:
        resolved_source = source_root.resolve()
        if resolved_source == resolved_destination:
            raise ValueError("Freeecode skills source cannot be .claude/skills")
        try:
            resolved_source.relative_to(resolved_destination)
        except ValueError:
            continue
        raise ValueError("Freeecode skills source cannot be inside .claude/skills")


def _collect_source_skills(source_roots: Sequence[Path]) -> dict[str, Path]:
    desired: dict[str, Path] = {}
    for source_root in source_roots:
        for entry in source_root.iterdir():
            if not entry.is_dir():
                continue
            skill_file = _find_skill_file(entry)
            if skill_file is None:
                continue
            skill_name = entry.name
            if skill_name in desired:
                raise RuntimeError(
                    f"Duplicate Freeecode skill name '{skill_name}' in "
                    f"{desired[skill_name]} and {entry}"
                )
            desired[skill_name] = entry.resolve()
    return desired


def _find_skill_file(skill_dir: Path) -> Path | None:
    for entry in skill_dir.iterdir():
        if entry.is_file() and entry.name.lower() == "skill.md":
            return entry
    return None


def _copy_skill_dir(source_dir: Path, destination_dir: Path) -> None:
    shutil.copytree(
        source_dir,
        destination_dir,
        ignore=lambda _dir, names: [
            name
            for name in names
            if name == MANAGED_MARKER or name.lower() in IGNORED_DIRS
        ],
    )
    skill_file = _find_skill_file(destination_dir)
    if skill_file and skill_file.name != "SKILL.md":
        target = destination_dir / "SKILL.md"
        if not target.exists():
            skill_file.replace(target)


def _remove_stale_managed_skills(
    destination_root: Path,
    source_roots: Sequence[Path],
    desired: dict[str, Path],
) -> None:
    if not destination_root.exists():
        return

    active_source_roots = {
        _relative_or_absolute(source_root, destination_root.parents[1])
        for source_root in source_roots
    }
    desired_names = set(desired)
    for destination_dir in destination_root.iterdir():
        if not destination_dir.is_dir() or destination_dir.name in desired_names:
            continue
        marker = _read_marker(destination_dir)
        if marker is None:
            continue
        if marker.get("managed_by") != "freeecode":
            continue
        if marker.get("source_root") not in active_source_roots:
            continue
        shutil.rmtree(destination_dir)


def _skill_signature(skill_dir: Path) -> dict[str, dict[str, int]]:
    signature: dict[str, dict[str, int]] = {}
    for path in sorted(skill_dir.rglob("*")):
        if _should_ignore_path(path, skill_dir) or not path.is_file():
            continue
        relative_path = path.relative_to(skill_dir).as_posix()
        stat = path.stat()
        signature[relative_path] = {
            "mtime_ns": stat.st_mtime_ns,
            "size": stat.st_size,
        }
    return signature


def _should_ignore_path(path: Path, root: Path) -> bool:
    relative_parts = path.relative_to(root).parts
    return any(
        part.lower() in IGNORED_DIRS or part == MANAGED_MARKER
        for part in relative_parts
    )


def _read_marker(destination_dir: Path) -> dict[str, Any] | None:
    marker_path = destination_dir / MANAGED_MARKER
    if not marker_path.exists():
        return None
    try:
        data = json.loads(marker_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _write_marker(destination_dir: Path, data: dict[str, Any]) -> None:
    marker_path = destination_dir / MANAGED_MARKER
    marker_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _relative_or_absolute(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())
