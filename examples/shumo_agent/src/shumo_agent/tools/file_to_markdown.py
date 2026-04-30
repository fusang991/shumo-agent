from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def convert_file_to_markdown(input_path: Path, *, use_plugins: bool = False) -> str:
    try:
        from markitdown import MarkItDown
    except ImportError as exc:
        raise RuntimeError(
            "Missing markitdown. Install with: "
            "conda run -n pytorch python -m pip install -e .[convert] --no-build-isolation"
        ) from exc

    converter = MarkItDown(enable_plugins=use_plugins)
    if hasattr(converter, "convert_local"):
        result = converter.convert_local(str(input_path))
    else:
        result = converter.convert(str(input_path))

    text = getattr(result, "text_content", None)
    if text is None:
        raise RuntimeError("MarkItDown returned no text_content")
    return str(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert a local file to Markdown using Microsoft MarkItDown.",
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="Input file path. Equivalent to --input.",
    )
    parser.add_argument(
        "--input",
        dest="input_path",
        help="Input file path. Prefer local files; URLs are intentionally unsupported.",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="output_path",
        help="Markdown output path. If omitted, markdown is printed to stdout.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacing an existing output file.",
    )
    parser.add_argument(
        "--use-plugins",
        action="store_true",
        help="Enable MarkItDown plugins if they are installed.",
    )
    return parser


def run(args: argparse.Namespace) -> dict[str, object] | str:
    input_value = args.input_path or args.source
    if not input_value:
        raise ValueError("Missing input file. Pass a positional source or --input.")

    input_path = Path(input_value).resolve()
    if not input_path.exists() or not input_path.is_file():
        raise FileNotFoundError(f"Input file does not exist: {input_path}")

    markdown = convert_file_to_markdown(input_path, use_plugins=args.use_plugins)
    if not args.output_path:
        return markdown

    output_path = Path(args.output_path).resolve()
    if output_path.exists() and not args.overwrite:
        raise FileExistsError(f"Output already exists; pass --overwrite: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")
    return {
        "status": "ok",
        "input": str(input_path),
        "output": str(output_path),
        "chars": len(markdown),
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = run(args)
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    if isinstance(result, str):
        print(result, end="" if result.endswith("\n") else "\n")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
