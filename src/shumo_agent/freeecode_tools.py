from __future__ import annotations


def build_freeecode_tools() -> dict[str, object]:
    try:
        from freeecode import CliTool
    except ImportError as exc:
        raise RuntimeError(
            "Freeecode is not installed. Install it with an editable/path dependency "
            "before building shumo Freeecode tools."
        ) from exc

    return {
        "native": ["all"],
        "cli": [
            CliTool(
                name="file_to_markdown",
                description=(
                    "Convert a local PDF, Word, PowerPoint, Excel, HTML, or other "
                    "MarkItDown-supported file to Markdown."
                ),
                examples=[
                    "shumo-file-to-markdown --input examples/shumo_agent/competition/2025/B题/B题.pdf "
                    "--output examples/shumo_agent/competition/2025/B题/problem.md --overwrite",
                ],
            ),
            CliTool(
                name="pdf_to_markdown",
                description="Alias for file_to_markdown when the input is a PDF problem statement.",
                examples=[
                    "shumo-file-to-markdown --input examples/shumo_agent/competition/2025/B题/B题.pdf "
                    "--output examples/shumo_agent/competition/2025/B题/problem.md --overwrite",
                ],
            ),
        ],
    }
