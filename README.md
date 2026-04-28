# Freeecode

Freeecode is a tiny Python bridge for embedding a local, configurable, Claude-Code-powered code agent into your own agents.

It has two goals:

- **Fast code-agent embedding**: call a local code agent from Python without rebuilding CLI wiring, model configuration, API key handling, or project execution flow.
- **Strong code-agent capability**: the embedded runtime in `engine/` is based on Claude Code, so Freeecode can reuse a mature code-agent layer for project understanding, shell/file workflows, and code-task execution.

Freeecode is not affiliated with Anthropic. The embedded engine is kept as a local runtime layer for research and integration experiments.

## Purpose

Freeecode is meant to make the code-agent step easy to embed:

- Use Python as the glue layer.
- Configure model, API key source, and base URL in one place.
- Call a single function with a prompt and get a response.
- Keep the underlying Claude Code engine configurable and mostly untouched.
- Keep `engine/` isolated from the Python public API.

## Layout

```text
freeecode/
  freeecode/       # Python package
  engine/          # Embedded Claude Code based runtime
  examples/
    basic.py       # Minimal Python example
    workflow_node.py
    local_tools.py
    context_usage.py
    human_cli.md
  pyproject.toml
```

## Quick Start

Set your DashScope API key in the environment first:

```powershell
$env:DASHSCOPE_API_KEY="your-key"
```

Use it from Python:

```python
from freeecode import AgentContext, FreeecodeAgent

agent = FreeecodeAgent(
    name="planner",
    system_prompt="You are a planning agent. Return concise plans only.",
)
result = agent.run("只回复 OK", context=AgentContext(cwd="."))
print(result.output)
```

A `FreeecodeAgent` instance keeps one Claude Code session by default. Reuse the same object for follow-up turns, or pass `new=True` to start a fresh session:

```python
agent.run("第一轮", context=AgentContext(cwd="."))
agent.run("继续上一轮", context=AgentContext(cwd="."))
agent.run("开启新任务", context=AgentContext(cwd="."), new=True)
```

Or run the included example:

```powershell
uv sync
uv run python .\examples\basic.py
```

The CLI engine is still available:

```powershell
claude-local
claude-local -p "只回复 OK"
```

## Input Modes

Freeecode has two input modes:

1. **Programmatic input via Python**

   Use this when Freeecode is embedded as a workflow node and receives output from another agent:

   ```python
   result = agent.run(previous_agent_output, context=AgentContext(cwd="."))
   ```

2. **Human input via Claude Code CLI**

   Use this when a human wants the original interactive Claude Code experience:

   ```powershell
   claude-local
   ```

   Freeecode intentionally does not reimplement Claude Code's chat UI. The CLI keeps native slash commands, skills, permissions, session behavior, and tool display.

## Examples

```powershell
uv run python .\examples\direct_claude.py
uv run python .\examples\basic.py
uv run python .\examples\workflow_node.py
uv run python .\examples\context_usage.py
uv run python .\examples\ten_turn_memory.py
uv run python .\examples\open_cli.py
```

`examples/local_tools.py` shows how to expose existing local commands as Freeecode-level tools. These are not Claude Code built-in tools; they are extra project commands that Claude Code can call through its own Bash tool when useful.

`examples/direct_claude.py` calls Claude Code directly through the Python interface. `examples/open_cli.py` proves that Python can stay as a thin interface layer while the human still uses Claude Code's native CLI. `examples/ten_turn_memory.py` runs a 10-turn Python loop with one Claude Code session ID, then prints `/context` output to verify context accounting.

## Engine Boundary

`engine/` is the embedded local code-agent runtime. The Python package should treat it as an implementation detail and interact through `engine/scripts/run-local.mjs` or the `claude-local` command. Avoid modifying `engine/src/` unless there is no external workaround.

Claude Code's built-in context, tool, and skill mechanisms are reused directly. Freeecode only wraps external control surfaces such as input, output, system prompts, local command tools, permissions, and working directory.
