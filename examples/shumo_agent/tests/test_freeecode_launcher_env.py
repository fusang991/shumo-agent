import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from freeecode.cli import _build_subprocess_env


def test_build_subprocess_env_normalizes_api_key_env_case(monkeypatch):
    monkeypatch.delenv("deepseek_api", raising=False)
    monkeypatch.setenv("DEEPSEEK_API", "test-key")

    env = _build_subprocess_env({}, {"api_key_env": "deepseek_api"})

    assert env["deepseek_api"] == "test-key"
