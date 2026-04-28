from pathlib import Path
from uuid import uuid4

from freeecode import AgentContext, FreeecodeAgent


project_root = Path(__file__).resolve().parents[1]
session_id = str(uuid4())

agent = FreeecodeAgent(
    name="memory-check",
    session_id=session_id,
    system_prompt=(
        "你正在参与一个上下文记忆测试。"
        "每轮回答要简短，并主动记住用户给出的编号和值。"
    ),
)
context = AgentContext(cwd=project_root)

for index in range(1, 11):
    user_input = input(f"[{index}/10] user> ").strip()
    if not user_input:
        user_input = f"第 {index} 轮没有额外输入，请回复你记住了第 {index} 轮。"

    result = agent.run(user_input, context=context, timeout=180)
    print(f"claude> {result.output}\n")

print("=== Context Usage ===")
print(agent.context_usage(context=context, timeout=180))
