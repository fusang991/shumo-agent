from pathlib import Path

from freeecode import AgentContext, CliTool, FreeecodeAgent, ProjectTool

# 展示 Freeecode 的三类工具配置：
# 1. native：Claude Code engine 原生工具开关。
# 2. cli：系统 PATH 里的命令，例如 python、iverilog、vvp、yosys。
# 3. project：项目内约定好的命令入口，可以附带描述、使用时机和示例。
# 这些工具不是新的执行器；它们会进入 prompt，agent 仍然通过 Claude Code 的 Bash/Read/Edit 等原生工具执行。

project_root = Path(__file__).resolve().parents[1]

agent = FreeecodeAgent(
    name="tool-aware-agent",
    system_prompt="你可以按需使用提供的本地命令工具，输出最终结论即可。",
    tools={
        # all 表示不限制 Claude Code 原生工具，直接使用 engine 默认工具集。
        # 可改成 ["code"]、["read_only"]、["none"] 或显式工具名列表。
        "native": ["all"],
        "cli": [
            CliTool(
                name="python",
                description="Run Python commands from the active environment.",
                examples=["python -m py_compile src/freeecode/__init__.py"],
            ),
        ],
        "project": [
            ProjectTool(
                name="python_compile",
                description="Check that the Freeecode Python package compiles.",
                command="python -m py_compile src/freeecode/__init__.py src/freeecode/agent.py src/freeecode/base.py src/freeecode/config.py",
                # when 是给模型看的选择条件，帮助它判断什么时候该用这个 project tool。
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
