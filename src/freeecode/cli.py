from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from uuid import uuid4

from .config import API_PROVIDERS, DEFAULT_BASE_URL, DEFAULT_MODEL, ENGINE, build_config
from .skills import sync_project_skills

SRC_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_FILE = REPO_ROOT / "config" / "user" / "runtime.yaml"
DEFAULT_MODEL_FILE = REPO_ROOT / "config" / "user" / "model.yaml"
DEFAULT_INITIAL_PROMPT = (
    "请按当前项目的 CLAUDE.md、可用 skills 和项目结构启动工作流。"
    "连续执行 {cycle_rounds} 轮闭环：理解输入与问题 -> 生成或更新计划 -> 执行必要工作 "
    "-> 验证评估结果 -> 决定下一步。"
    "不要等待人工确认，除非将执行破坏性或不可逆操作。最后输出这 {cycle_rounds} 轮做了什么、当前结论和下一步建议。"
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="打开一个由 Freeecode 配置好的 Claude CLI 会话。")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_FILE), help="Freeecode runtime 配置文件路径。")
    parser.add_argument("--cwd", help="Claude CLI 会话的项目工作目录。")
    parser.add_argument("--dry-run", action="store_true", help="只打印启动命令，不启动 Claude CLI。")
    parser.add_argument("--api-provider", choices=sorted(API_PROVIDERS), help="临时覆盖模型服务提供商。")
    parser.add_argument("--skip-auth-check", action="store_true", help="跳过本地接口密钥环境变量检查。")
    parser.add_argument("--show-system-prompt", action="store_true", help="打印 Freeecode 注入的系统提示词。")
    parser.add_argument("--print", dest="print_prompt", help="运行一次非交互提示词后退出。")
    parser.add_argument("prefill", nargs=argparse.REMAINDER, help="可选的交互式提示词预填内容。")
    args, passthrough = parser.parse_known_args(argv)

    config_path = _resolve_config_path(Path(args.config).expanduser())
    try:
        config = load_config(config_path)
    except (FileNotFoundError, ValueError) as error:
        print(f"[freeecode] {error}", file=sys.stderr)
        return 2
    if args.api_provider:
        config["provider"] = args.api_provider
    config_dir = config_path.parent
    cwd = _resolve_path(args.cwd or config.get("cwd") or ".", config_dir)
    if not cwd.exists():
        print(f"[freeecode] 工作目录不存在：{cwd}", file=sys.stderr)
        return 2
    engine = Path(config.get("engine_path") or ENGINE).expanduser()
    if not engine.is_absolute():
        engine = (config_dir / engine).resolve()

    write_engine_config(engine, config)
    sync_project_skills(
        cwd,
        config.get("skills", "auto"),
        allow_unmanaged_overwrite=_bool(config.get("allow_unmanaged_skill_overwrite"), False),
    )

    system_prompt = build_system_prompt(cwd=cwd, config_path=config_path)
    if args.show_system_prompt:
        print(system_prompt)
        return 0
    api_config = _resolve_api_config(config)
    launch_env = _build_subprocess_env(config, api_config)
    if not args.dry_run and not args.skip_auth_check:
        auth_error = _api_key_error(config, api_config)
        if auth_error:
            print(auth_error, file=sys.stderr)
            return 2

    prefill = " ".join(args.prefill).strip()
    cycle_rounds = _positive_int(config.get("cycle_rounds"), 3)
    initial_prompt = _build_initial_prompt(config, cycle_rounds, config_dir)
    should_auto_start = (
        args.print_prompt is None
        and _bool(config.get("auto_start"), True)
        and bool(initial_prompt)
    )
    interactive_after_cycle = _bool(config.get("interactive_after_cycle"), False)

    if should_auto_start:
        session_id = str(uuid4())
        initial_command = build_command(
            engine=engine,
            config=config,
            system_prompt=system_prompt,
            print_prompt=initial_prompt,
            prefill="",
            passthrough=passthrough,
            session_id=session_id,
            resume_session_id=None,
        )
        resume_command = build_command(
            engine=engine,
            config=config,
            system_prompt=system_prompt,
            print_prompt=None,
            prefill=prefill,
            passthrough=passthrough,
            session_id=None,
            resume_session_id=session_id,
        )
        if args.dry_run:
            print("# auto-start")
            print(" ".join(_quote(part) for part in initial_command))
            if interactive_after_cycle:
                print("# resume")
                print(" ".join(_quote(part) for part in resume_command))
            return 0

        if _bool(config.get("show_io"), True):
            _print_cycle_input(initial_prompt, cycle_rounds, session_id, api_config)
        first_status = subprocess.call(initial_command, cwd=str(cwd), env=launch_env)
        if _bool(config.get("show_io"), True):
            _print_cycle_result(first_status, interactive_after_cycle)
        if first_status != 0 or not interactive_after_cycle:
            return first_status
        if _bool(config.get("show_io"), True):
            print(
                f"\n[freeecode] 恢复 Claude Code 会话供人工继续交互：{session_id}\n",
                flush=True,
            )
        return subprocess.call(resume_command, cwd=str(cwd), env=launch_env)

    command = build_command(
        engine=engine,
        config=config,
        system_prompt=system_prompt,
        print_prompt=args.print_prompt,
        prefill=prefill,
        passthrough=passthrough,
        session_id=None,
        resume_session_id=None,
    )
    if args.dry_run:
        print(" ".join(_quote(part) for part in command))
        return 0

    return subprocess.call(command, cwd=str(cwd), env=launch_env)


def load_config(path: Path) -> dict[str, Any]:
    model_config = _load_model_config(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Freeecode runtime 配置不存在：{path}\n"
            "默认配置路径是：config/user/runtime.yaml\n"
            "历史 runtime 配置已迁移到：system/runtime/"
        )
    data = _parse_simple_yaml(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Config must be a YAML mapping: {path}")
    config = _flatten_config(data)
    return {**model_config, **config}


def _resolve_config_path(path: Path) -> Path:
    resolved = path.resolve()
    if resolved.exists():
        return resolved

    legacy = _resolve_legacy_config_path(resolved)
    if legacy is not None:
        print(f"[freeecode] 兼容旧配置路径：{resolved} -> {legacy}", file=sys.stderr)
        return legacy

    return resolved


def _resolve_legacy_config_path(path: Path) -> Path | None:
    legacy_root = REPO_ROOT / "config" / "runtime"
    try:
        relative = path.relative_to(legacy_root.resolve())
    except ValueError:
        return None

    candidate = REPO_ROOT / "system" / "runtime" / relative
    return candidate.resolve() if candidate.exists() else None


def _load_model_config(config_path: Path | None = None) -> dict[str, Any]:
    candidates: list[Path] = []
    if config_path is not None:
        candidates.append(config_path.parent / "model.yaml")
    candidates.extend([DEFAULT_MODEL_FILE, REPO_ROOT / "model.yaml"])

    model_file = next((candidate for candidate in candidates if candidate.exists()), None)
    if model_file is None:
        return {}
    data = _parse_simple_yaml(model_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Model config must be a YAML mapping: {model_file}")
    return _flatten_config(data)


def write_engine_config(engine: Path, config: dict[str, Any]) -> None:
    engine.mkdir(parents=True, exist_ok=True)
    api_config = _resolve_api_config(config)
    engine_config = build_config(
        model=api_config["model"],
        api_key_env=api_config["api_key_env"],
        base_url=api_config["base_url"],
        small_fast_model=(
            str(config["small_fast_model"]) if config.get("small_fast_model") else api_config["model"]
        ),
        env=_string_dict(config.get("env") or {}),
    )
    engine_config["bare"] = _bool(config.get("bare"), False)
    engine_config["noChrome"] = _bool(config.get("no_chrome"), True)
    engine_config["disableProxyEnv"] = _bool(config.get("disable_proxy_env"), True)
    if config.get("api_key"):
        engine_config["apiKey"] = str(config["api_key"])
    (engine / "claude-code.local.json").write_text(
        json.dumps(engine_config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def build_command(
    *,
    engine: Path,
    config: dict[str, Any],
    system_prompt: str,
    print_prompt: str | None,
    prefill: str,
    passthrough: list[str],
    session_id: str | None = None,
    resume_session_id: str | None = None,
) -> list[str]:
    command = [
        "node",
        str(engine / "scripts" / "run-local.mjs"),
        "--append-system-prompt",
        system_prompt,
    ]
    permission_mode = str(config.get("permission_mode") or "bypassPermissions")
    if _bool(config.get("dangerously_skip_permissions"), True):
        command.append("--dangerously-skip-permissions")
    command.extend(["--permission-mode", permission_mode])
    if session_id:
        command.extend(["--session-id", session_id])
    if resume_session_id:
        command.extend(["--resume", resume_session_id])
    if print_prompt is not None:
        command.extend(["-p", print_prompt])
    elif prefill:
        command.extend(["--prefill", prefill])
    command.extend(str(item) for item in config.get("extra_args") or [])
    command.extend(passthrough)
    return command


def build_system_prompt(*, cwd: Path, config_path: Path) -> str:
    tool_path = SRC_ROOT / "freeecode" / "tools" / "markitdown_cli.py"
    return f"""Freeecode 运行时架构：
- 你正在一个由 Freeecode 启动的 Claude CLI 会话中运行。
- Freeecode 只是一个薄启动器：它完成模型配置、暴露本地命令行工具、同步技能，并注入本提示词。
- 不要假设 Freeecode 会管理单独的会话目录。请根据项目结构和 CLAUDE.md 决定 Markdown、代码、计划、验证记录和输出文件应该放在哪里。
- 在做领域判断前，先遵守项目本地说明和已同步技能。
- 自主按这个闭环推进：检查输入 -> 理解问题 -> 制定计划 -> 用工具或代码执行 -> 验证结果 -> 决定下一步。
- 除非下一步具有破坏性或不可逆，否则可以直接编辑项目代码、LaTeX 和生成产物，不需要等待用户确认。

项目上下文：
- 会话工作目录：{cwd}
- Freeecode 配置：{config_path}
- 请阅读 CLAUDE.md 和已同步的项目技能，遵守其中的领域布局和工作流规则。

文档转换工具：
- 遇到需要读取为 Markdown 的 PDF、Excel、Word、PowerPoint 或类似源文件时，使用 Microsoft MarkItDown 命令行工具。
- 已安装 Freeecode 环境中的首选命令：freeecode-markitdown <输入文件> --output <输出.md> --overwrite
- 源码树回退命令：python "{tool_path}" <输入文件> --output <输出.md> --overwrite
- 输出路径由你选择。为了便于审计，应把输出放在源文件附近，或放进命名清楚的项目产物目录。
"""


def _build_initial_prompt(config: dict[str, Any], cycle_rounds: int, config_dir: Path | None = None) -> str:
    prompt_file = config.get("initial_prompt_file")
    if prompt_file:
        base = config_dir or Path.cwd()
        prompt_path = _resolve_path(str(prompt_file), base)
        prompt = prompt_path.read_text(encoding="utf-8")
    else:
        prompt = str(config.get("initial_prompt") or DEFAULT_INITIAL_PROMPT)
    prompt = prompt.strip()
    return prompt.replace("{cycle_rounds}", str(cycle_rounds))


def _resolve_api_config(config: dict[str, Any]) -> dict[str, str]:
    provider_name = str(config.get("provider") or config.get("api_provider") or "dashscope")
    provider = API_PROVIDERS.get(provider_name, API_PROVIDERS["dashscope"])
    return {
        "api_key_env": str(config.get("api_key_env") or provider["api_key_env"]),
        "base_url": str(config.get("base_url") or provider["base_url"] or DEFAULT_BASE_URL),
        "model": str(config.get("model") or provider["model"] or DEFAULT_MODEL),
    }


def _api_key_error(config: dict[str, Any], api_config: dict[str, str]) -> str | None:
    if config.get("api_key"):
        return None
    key_env = api_config["api_key_env"]
    if _read_env_value(key_env):
        return None
    provider = str(config.get("provider") or config.get("api_provider") or "dashscope")
    return (
        "\n"
        "[freeecode] 缺少接口密钥\n"
        f"[freeecode] 服务商：{provider}\n"
        f"[freeecode] 模型：{api_config['model']}\n"
        f"[freeecode] 基础地址：{api_config['base_url']}\n"
        f"[freeecode] 需要的环境变量：{key_env}\n\n"
        "请把它设置为 PowerShell、用户级或系统级环境变量，然后重新运行：\n"
        f"$env:{key_env}=\"your-key\"\n"
        "uv run freeecode --config .\\config\\user\\runtime.yaml\n"
    )


def _build_subprocess_env(config: dict[str, Any], api_config: dict[str, str]) -> dict[str, str]:
    env = os.environ.copy()
    if config.get("api_key"):
        return env
    key_env = api_config["api_key_env"]
    value = _getenv_case_insensitive_from(env, key_env)
    if value:
        env[key_env] = value
        return env
    value = _read_persistent_env_value(key_env)
    if value:
        env[key_env] = value
    return env


def _read_env_value(name: str) -> str | None:
    return _getenv_case_insensitive_from(os.environ, name) or _read_persistent_env_value(name)


def _getenv_case_insensitive_from(env: Mapping[str, str], name: str) -> str | None:
    value = env.get(name)
    if value:
        return value
    target = name.lower()
    for key, item in env.items():
        if key.lower() == target and item:
            return item
    return None


def _read_persistent_env_value(name: str) -> str | None:
    if sys.platform != "win32":
        return None
    try:
        import winreg
    except ImportError:
        return None

    registry_locations = (
        (winreg.HKEY_CURRENT_USER, r"Environment"),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
        ),
    )
    target = name.lower()
    for hive, key_path in registry_locations:
        try:
            with winreg.OpenKey(hive, key_path) as key:
                index = 0
                while True:
                    try:
                        value_name, value, _value_type = winreg.EnumValue(key, index)
                    except OSError:
                        break
                    if value_name.lower() == target and value:
                        return str(value)
                    index += 1
        except OSError:
            continue
    return None


def _print_cycle_input(
    prompt: str,
    cycle_rounds: int,
    session_id: str,
    api_config: dict[str, str],
) -> None:
    print(
        "\n"
        "[freeecode] 自动闭环输入\n"
        f"[freeecode] 会话 ID：{session_id}\n"
        f"[freeecode] 闭环轮数：{cycle_rounds}\n"
        f"[freeecode] 接口密钥环境变量：{api_config['api_key_env']}\n"
        f"[freeecode] 模型：{api_config['model']}\n"
        f"[freeecode] 基础地址：{api_config['base_url']}\n"
        "[freeecode] >>> 模型输入开始\n"
        f"{prompt}\n"
        "[freeecode] <<< 模型输入结束\n"
        "[freeecode] Claude Code 输出和工具执行日志会从下面开始流式打印。\n",
        flush=True,
    )


def _print_cycle_result(status: int, interactive_after_cycle: bool) -> None:
    next_step = (
        "将恢复为人工交互"
        if status == 0 and interactive_after_cycle
        else "将退出"
    )
    print(
        "\n"
        "[freeecode] 自动闭环结束\n"
        f"[freeecode] 退出码：{status}\n"
        f"[freeecode] 下一步：{next_step}\n",
        flush=True,
    )


def _resolve_path(value: str | Path, base: Path) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path.resolve()
    return (base / path).resolve()


def _flatten_config(data: dict[str, Any]) -> dict[str, Any]:
    flattened = dict(data)
    for section in ("api", "engine", "runtime"):
        value = data.get(section)
        if isinstance(value, dict):
            flattened.update(value)
    return flattened


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    root: dict[str, Any] = {}
    current_section: dict[str, Any] | None = None
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if ":" not in stripped:
            raise ValueError(f"Unsupported YAML line: {raw_line}")
        key, raw_value = stripped.split(":", 1)
        key = key.strip()
        value = raw_value.strip()
        if indent == 0:
            if value == "":
                current_section = {}
                root[key] = current_section
            else:
                root[key] = _parse_scalar(value)
                current_section = None
        elif indent == 2 and current_section is not None:
            current_section[key] = _parse_scalar(value)
        else:
            raise ValueError(f"Only top-level and one nested mapping level are supported: {raw_line}")
    return root


def _parse_scalar(value: str) -> Any:
    if value in ("null", "None", "~"):
        return None
    if value in ("true", "True"):
        return True
    if value in ("false", "False"):
        return False
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    return value


def _bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _positive_int(value: Any, default: int) -> int:
    if value is None:
        return default
    try:
        parsed = int(str(value))
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def _string_dict(value: dict[str, Any]) -> dict[str, str]:
    return {str(key): str(item) for key, item in value.items() if item is not None}


def _quote(value: str) -> str:
    if not value or any(char.isspace() for char in value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
