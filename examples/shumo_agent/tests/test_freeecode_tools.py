from __future__ import annotations

import sys
import types

from shumo_agent.freeecode_tools import build_freeecode_tools


class _FakeCliTool:
    def __init__(self, name: str, description: str, examples: list[str]) -> None:
        self.name = name
        self.description = description
        self.examples = examples


def test_build_freeecode_tools_exposes_markdown_cli_tools(monkeypatch):
    fake_module = types.SimpleNamespace(CliTool=_FakeCliTool)
    monkeypatch.setitem(sys.modules, "freeecode", fake_module)

    tools = build_freeecode_tools()

    cli_tools = tools["cli"]
    assert [tool.name for tool in cli_tools] == ["file_to_markdown", "pdf_to_markdown"]
    assert "B题.pdf" in cli_tools[0].examples[0]
