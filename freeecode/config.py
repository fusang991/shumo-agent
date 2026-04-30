from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
ENGINE = PACKAGE_ROOT / "engine"
CONFIG = ENGINE / "claude-code.local.json"
DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/apps/anthropic"
DEFAULT_MODEL = "qwen3.6-max-preview"
DEEPSEEK_BASE_URL = "https://api.deepseek.com/anthropic"
DEEPSEEK_MODEL = "deepseek-v4-flash"

API_PROVIDERS = {
    "dashscope": {
        "api_key_env": "DASHSCOPE_API_KEY",
        "base_url": DEFAULT_BASE_URL,
        "model": DEFAULT_MODEL,
    },
    "deepseek": {
        "api_key_env": "deepseek_api",
        "base_url": DEEPSEEK_BASE_URL,
        "model": DEEPSEEK_MODEL,
    },
}


def build_config(
    model: str = DEFAULT_MODEL,
    api_key_env: str = "DASHSCOPE_API_KEY",
    base_url: str = DEFAULT_BASE_URL,
    small_fast_model: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict:
    return {
        "apiKeyEnv": api_key_env,
        "baseUrl": base_url,
        "model": model,
        "smallFastModel": small_fast_model or model,
        "bare": False,
        "noChrome": True,
        "disableProxyEnv": True,
        "env": {
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": model,
            "ANTHROPIC_DEFAULT_SONNET_MODEL": model,
            "ANTHROPIC_DEFAULT_OPUS_MODEL": model,
            "CLAUDE_CODE_SUBAGENT_MODEL": model,
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1",
            "CLAUDE_CODE_DISABLE_MOUSE": "1",
            "CLAUDE_CODE_NO_FLICKER": "0",
            "DISABLE_AUTOUPDATER": "1",
            "DISABLE_INSTALLATION_CHECKS": "1",
            "DISABLE_TELEMETRY": "1",
            **dict(env or {}),
        },
    }


def configure(
    model: str = DEFAULT_MODEL,
    api_key_env: str = "DASHSCOPE_API_KEY",
    base_url: str = DEFAULT_BASE_URL,
    small_fast_model: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict:
    config = build_config(
        model=model,
        api_key_env=api_key_env,
        base_url=base_url,
        small_fast_model=small_fast_model,
        env=env,
    )
    CONFIG.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return config


def ensure_config() -> dict:
    if not CONFIG.exists():
        return configure()
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return configure()
    if config.get("bare") is not False:
        config["bare"] = False
        CONFIG.write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return config
