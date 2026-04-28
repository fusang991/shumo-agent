from pathlib import Path

from freeecode import AgentContext, FreeecodeAgent

agent = FreeecodeAgent(
    name="basic",
    system_prompt="你是一个简洁的 code agent，严格按用户要求输出。",
)
context = AgentContext(cwd=Path(__file__).resolve().parents[1])

print(agent.run("只回复 OK", context=context).output)
