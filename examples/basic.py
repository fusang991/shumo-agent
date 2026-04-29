from pathlib import Path

from freeecode import AgentContext, FreeecodeAgent

# 最小 FreeecodeAgent 示例。
# 用途：验证 Python wrapper 能启动 engine、读取配置、完成一次非交互式调用。
# 前置：需要先设置 DASHSCOPE_API_KEY，或在 CodeAgent 中改成你的 api_key_env/base_url/model。

agent = FreeecodeAgent(
    name="basic",
    # system_prompt 会通过 --append-system-prompt 追加到 Claude Code 默认系统提示后。
    system_prompt="你是一个简洁的 code agent，严格按用户要求输出。",
)

# cwd 是 agent 看到的项目根目录，也决定 .claude/skills、CLAUDE.md 等项目配置的发现位置。
context = AgentContext(cwd=Path(__file__).resolve().parents[1])

print(agent.run("只回复 OK", context=context).output)
