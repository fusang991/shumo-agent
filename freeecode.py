from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_source_package() -> None:
    root = Path(__file__).resolve().parent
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
    _load_source_package()
    from freeecode.cli import main as cli_main

    return cli_main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
