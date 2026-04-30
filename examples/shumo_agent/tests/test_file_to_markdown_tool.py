from __future__ import annotations

import sys
import types

from shumo_agent.tools.file_to_markdown import main


class _FakeResult:
    text_content = "# Converted\n\ncontent\n"


class _FakeMarkItDown:
    def __init__(self, enable_plugins: bool = False) -> None:
        self.enable_plugins = enable_plugins

    def convert_local(self, path: str) -> _FakeResult:
        assert path
        return _FakeResult()


def test_file_to_markdown_writes_output(tmp_path, monkeypatch, capsys):
    fake_module = types.SimpleNamespace(MarkItDown=_FakeMarkItDown)
    monkeypatch.setitem(sys.modules, "markitdown", fake_module)

    source = tmp_path / "input.pdf"
    output = tmp_path / "output.md"
    source.write_bytes(b"%PDF-1.4")

    exit_code = main(["--input", str(source), "--output", str(output)])

    assert exit_code == 0
    assert output.read_text(encoding="utf-8") == _FakeResult.text_content
    assert '"status": "ok"' in capsys.readouterr().out


def test_file_to_markdown_refuses_existing_output(tmp_path, monkeypatch, capsys):
    fake_module = types.SimpleNamespace(MarkItDown=_FakeMarkItDown)
    monkeypatch.setitem(sys.modules, "markitdown", fake_module)

    source = tmp_path / "input.pdf"
    output = tmp_path / "output.md"
    source.write_bytes(b"%PDF-1.4")
    output.write_text("old", encoding="utf-8")

    exit_code = main([str(source), "--output", str(output)])

    assert exit_code == 1
    assert "Output already exists" in capsys.readouterr().err
