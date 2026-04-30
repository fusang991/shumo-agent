from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="freeecode-markitdown",
        description="Convert PDF, Office, and spreadsheet files to Markdown with Microsoft MarkItDown.",
    )
    parser.add_argument("input", nargs="?", help="Input file to convert.")
    parser.add_argument("--input", dest="input_option", help="Input file to convert.")
    parser.add_argument("-o", "--output", help="Markdown output path. Defaults to <input>.md.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite an existing output file.")
    parser.add_argument("--stdout", action="store_true", help="Print Markdown to stdout instead of writing a file.")
    args = parser.parse_args(argv)

    input_value = args.input_option or args.input
    if not input_value:
        parser.error("an input file is required")

    input_path = Path(input_value).expanduser().resolve()
    if not input_path.exists() or not input_path.is_file():
        print(f"Input file does not exist: {input_path}", file=sys.stderr)
        return 2

    try:
        from markitdown import MarkItDown
    except ImportError:
        print(
            "Microsoft MarkItDown is not installed. Install it with "
            "`pip install 'markitdown[pdf,docx,pptx,xlsx,xls]'` or `uv sync --extra convert`.",
            file=sys.stderr,
        )
        return 1

    result = MarkItDown().convert(str(input_path))
    markdown = getattr(result, "text_content", None)
    if markdown is None:
        markdown = str(result)

    if args.stdout:
        sys.stdout.write(markdown)
        if markdown and not markdown.endswith("\n"):
            sys.stdout.write("\n")
        return 0

    output_path = Path(args.output).expanduser().resolve() if args.output else input_path.with_suffix(".md")
    if output_path.exists() and not args.overwrite:
        print(f"Output file already exists, pass --overwrite to replace it: {output_path}", file=sys.stderr)
        return 2

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
