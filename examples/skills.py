from pathlib import Path

from freeecode import AgentContext, FreeecodeAgent

# Freeecode skill 兼容层示例。
# 用途：验证项目根目录 skills/ 或 skill/ 会被同步到 .claude/skills/。
# 目录格式：
#   skills/<skill-name>/SKILL.md
# 同步后 Claude Code engine 仍然按原生 skill 机制加载。

project_root = Path(__file__).resolve().parents[1]

agent = FreeecodeAgent(
    name="skill-aware-agent",
    # auto：只在 project_root 根目录查找 skills/ 或 skill/，不递归搜索。
    # False：关闭 Freeecode skill 同步，只使用原生 .claude/skills。
    # "my_skills"：指定一个自定义 skill 根目录。
    skills="auto",
)

result = agent.run(
    "如果这个项目根目录有 skills/ 或 skill/，先按可用 skill 的工作流处理任务。只回复 OK。",
    context=AgentContext(cwd=project_root),
)
print(result.output)
