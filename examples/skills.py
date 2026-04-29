from pathlib import Path

from freeecode import AgentContext, FreeecodeAgent

project_root = Path(__file__).resolve().parents[1]

agent = FreeecodeAgent(
    name="skill-aware-agent",
    skills="auto",
)

result = agent.run(
    "如果这个项目根目录有 skills/ 或 skill/，先按可用 skill 的工作流处理任务。只回复 OK。",
    context=AgentContext(cwd=project_root),
)
print(result.output)
