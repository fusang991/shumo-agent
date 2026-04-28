from pathlib import Path

from freeecode import AgentContext, FreeecodeAgent

project_root = Path(__file__).resolve().parents[1]

planner = FreeecodeAgent(
    name="planner",
    system_prompt=(
        "你是 workflow 中的 plan node。"
        "只基于输入产出简洁计划，不执行代码，不输出多余解释。"
    ),
)

previous_agent_output = "用户想把项目整理成可复用的 Python code-agent wrapper。"
context = AgentContext(cwd=project_root)

result = planner.run(previous_agent_output, context=context)
print(result.output)
