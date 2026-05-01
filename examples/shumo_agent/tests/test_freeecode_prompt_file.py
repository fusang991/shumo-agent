import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from freeecode.cli import _build_initial_prompt


def test_initial_prompt_can_be_loaded_from_file(tmp_path):
    prompt_file = tmp_path / "cycle.txt"
    prompt_file.write_text("执行 {cycle_rounds} 轮测试。", encoding="utf-8")

    prompt = _build_initial_prompt(
        {"initial_prompt_file": "cycle.txt"},
        cycle_rounds=5,
        config_dir=tmp_path,
    )

    assert prompt == "执行 5 轮测试。"
