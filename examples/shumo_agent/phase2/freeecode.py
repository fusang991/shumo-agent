from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _find_repo_root() -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "freeecode" / "__init__.py").exists() and (
            parent / "freeecode.config.yaml"
        ).exists():
            return parent
    raise RuntimeError("Unable to find the Freeecode repository root")


def _load_source_package(root: Path) -> None:
    package_dir = root / "freeecode"
    spec = importlib.util.spec_from_file_location(
        "freeecode",
        package_dir / "__init__.py",
        submodule_search_locations=[str(package_dir)],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load the local freeecode package")
    module = importlib.util.module_from_spec(spec)
    sys.modules["freeecode"] = module
    spec.loader.exec_module(module)


def main() -> int:
    root = _find_repo_root()
    _load_source_package(root)

    from freeecode.cli import main as cli_main

    args = sys.argv[1:]
    if not any(arg == "--config" or arg.startswith("--config=") for arg in args):
        args = ["--config", str(root / "freeecode.config.yaml"), *args]
    if not any(arg == "--cwd" or arg.startswith("--cwd=") for arg in args):
        args = ["--cwd", str(root), *args]
    return cli_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
