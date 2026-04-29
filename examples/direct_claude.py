from pathlib import Path

from freeecode import ask

# 最直接的 ask() 示例。
# 用途：绕过 FreeecodeAgent 类，直接测试 engine/scripts/run-local.mjs 是否可用。
# 如果这个能跑，说明本地 engine、模型配置、API key 基本没问题。
# ask() 默认也会同步 project_root/skills 到 project_root/.claude/skills。

project_root = Path(__file__).resolve().parents[1]

print(ask("只回复 OK", cwd=project_root, timeout=180))
