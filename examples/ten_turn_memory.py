from pathlib import Path

from freeecode import AgentContext, FreeecodeAgent

# 10 轮会话记忆测试。
# 用途：验证同一个 FreeecodeAgent 实例默认复用同一个 Claude Code session。
# 如果想强制开启新 session，可以调用 agent.run(..., new=True)。
# 跑完后会输出 /context，方便检查上下文累计情况。

project_root = Path(__file__).resolve().parents[1]

agent = FreeecodeAgent(
    name="memory-check",
    system_prompt=(
        "你正在参与一个上下文记忆测试。"
        "每轮回答要简短，并主动记住用户给出的编号和值。"
    ),
)
context = AgentContext(cwd=project_root)

for index in range(1, 11):
    # 每一轮都会复用 agent 内部的 session_id；第二轮开始会走 --resume。
    user_input = input(f"[{index}/10] user> ").strip()
    if not user_input:
        user_input = f"第 {index} 轮没有额外输入，请回复你记住了第 {index} 轮。"

    result = agent.run(user_input, context=context, timeout=180)
    print(f"claude> {result.output}\n")

print("=== Context Usage ===")
# context_usage() 也复用同一个 agent session，用来观察当前会话的上下文占用。
print(agent.context_usage(context=context, timeout=180))
