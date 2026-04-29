from pathlib import Path

from freeecode import open_cli

# 打开原生 Claude Code 交互式 CLI。
# 用途：验证 Freeecode 没有破坏 Claude Code 自己的交互体验。
# 这个示例会占用终端，退出 CLI 后 Python 进程才会结束。


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[1]
    raise SystemExit(open_cli(cwd=project_root))
