from pathlib import Path

from freeecode import AgentContext, CliTool, FreeecodeAgent, ProjectTool

project_root = Path(__file__).resolve().parents[1]

agent = FreeecodeAgent(
    name="tool-aware-agent",
    system_prompt="你可以按需使用提供的本地命令工具，输出最终结论即可。",
    tools={
        "native": ["all"],
        "cli": [
            CliTool(
                name="python",
                description="Run Python commands from the active environment.",
                examples=["python -m py_compile freeecode/__init__.py"],
            ),
        ],
        "project": [
            ProjectTool(
                name="python_compile",
                description="Check that the Freeecode Python package compiles.",
                command="python -m py_compile freeecode/__init__.py freeecode/agent.py freeecode/base.py freeecode/config.py",
                when="Use this before changing or releasing the Python wrapper.",
            ),
            ProjectTool(
                name="context_usage",
                description="Show Claude Code context usage for the current project.",
                command='python -c "from freeecode import context_usage; print(context_usage(timeout=60))"',
            ),
        ],
    },
)

context = AgentContext(cwd=project_root)

result = agent.run(
    "检查这个项目当前 Python 包是否可编译。你可以使用我提供的本地工具。",
    context=context,
)
print(result.output)
