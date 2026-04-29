from pathlib import Path

from freeecode import context_usage

# 查询当前项目的 Claude Code 上下文占用。
# 用途：调试 prompt、skills、CLAUDE.md、会话历史等是否把上下文撑得太大。
# 注意：这是 direct helper，不会复用某个 FreeecodeAgent 实例的 session。
# context_usage() 默认也会同步 project_root/skills 到 project_root/.claude/skills。

project_root = Path(__file__).resolve().parents[1]

print(context_usage(cwd=project_root, timeout=60))
