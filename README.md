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
    shumo_agent/   # Full mathematical-modeling agent example
    human_cli.md
  pyproject.toml
```

## Quick Start

For the shumo phase2 workflow, set the DeepSeek API key in the environment first:

```powershell
$env:deepseek_api="your-key"
```

Open the Freeecode launcher, which configures the local Claude Code engine, injects the project/system prompt, syncs skills, and then hands control to the native Claude CLI:

```powershell
cd .\examples\shumo_agent\phase2
uv run python .\freeecode.py
```

The phase2 launcher reads `examples/shumo_agent/freeecode.config.yaml`. For mathematical-modeling work, `examples/shumo_agent/CLAUDE.md` and `examples/shumo_agent/skills/shumo/SKILL.md` tell Claude to inspect the project, convert PDF/Excel inputs when useful, plan, implement, validate, and continue without Freeecode managing a separate session directory.

By default, the launcher submits `runtime.initial_prompt` so Claude starts the modeling workflow immediately. `runtime.cycle_rounds` controls how many loop iterations are in one automatic cycle, and `runtime.interactive_after_cycle` controls whether the launcher resumes the same Claude Code session for optional human interaction after the cycle. The default is `false`, so one cycle runs automatically and exits. `runtime.show_io` prints the automatic LLM input and cycle boundaries while Claude Code streams its normal answer and tool output.

Optional document conversion uses Microsoft MarkItDown:

```powershell
uv sync --extra convert
uv run freeecode-markitdown .\competition\problem.pdf --output .\competition\problem.md --overwrite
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
uv run python .\examples\skills.py
```

`examples/local_tools.py` shows how to expose existing local commands as Freeecode-level tools. These are not Claude Code built-in tools; they are extra tool hints that Claude Code can call through its own Bash tool when useful.

`examples/shumo_agent/` is a larger mathematical-modeling example. It keeps a deterministic LangGraph baseline and exposes project internals such as document conversion as CLI tools for Freeecode to call.

## Tool Design

Freeecode keeps Claude Code's native tool loop. The Python layer only decides what native tools are enabled and what local capabilities should be described to the agent.

```python
from freeecode import CliTool, FreeecodeAgent, ProjectTool

agent = FreeecodeAgent(
    tools={
        "native": ["all"],
        "cli": [
            CliTool(
                name="iverilog",
                description="Compile Verilog sources with Icarus Verilog.",
                examples=["iverilog -o sim.out tb.v"],
            ),
        ],
        "project": [
            ProjectTool(
                name="cad_backend",
                description="Run curated CAD contest backend functions.",
                command="python -m cad_contest.tools",
                function_catalog="tools/cad_backend.functions.json",
                examples=["python -m cad_contest.tools build-graph design.json"],
            ),
        ],
    }
)
```

`native` controls Claude Code built-in tools. Supported presets are:

- `all`: use the engine default tool set.
- `bare`: minimal engine mode with Bash, Read, and Edit.
- `code`: Bash, Read, Edit, Write, Glob, and Grep.
- `read_only`: Read, Glob, and Grep.
- `none`: disable native tools.

You can also pass explicit native tool names, for example `{"native": ["Bash", "Read", "Grep"]}`.

`cli` describes executables already available on `PATH`, such as `iverilog`, `vvp`, `pytest`, or `yosys`.

`project` describes repository-specific command surfaces. A `ProjectTool` may point to a function catalog file with function names, descriptions, arguments, and examples. The catalog is intentionally separate from the Python wrapper: Freeecode tells the agent where the catalog is, and the engine reads it before choosing which subfunction or command arguments to run.

## Skill Design

Freeecode supports Claude Code's native skill format without making users place files directly under `.claude/skills`.

The recommended Freeecode layout is:

```text
skills/
  cad-debug/
    SKILL.md
    references.md
```

On each agent run, `FreeecodeAgent(skills="auto")` checks only the project root for a `skills/` or `skill/` directory. The lookup is case-insensitive and non-recursive; `skills/` wins over `skill/` if both exist.

Freeecode then syncs valid skill directories into Claude Code's native location:

```text
.claude/skills/<skill-name>/
```

Each synced skill gets a `.freeecode-managed.json` marker. Freeecode will update or delete only marked directories. If `.claude/skills/<skill-name>/` already exists without that marker, Freeecode raises an error instead of overwriting a user's native Claude Code skill.

You can disable or override the sync:

```python
FreeecodeAgent(skills=False)          # do not sync Freeecode root skills
FreeecodeAgent(skills="my_skills")    # explicit root-level skill directory
FreeecodeAgent(skills=["skills", "team_skills"])
```

The direct helpers also sync root skills by default:

```python
ask("...", cwd=project_root)
context_usage(cwd=project_root)
open_cli(cwd=project_root)
```

`examples/direct_claude.py` calls Claude Code directly through the Python interface. `examples/open_cli.py` proves that Python can stay as a thin interface layer while the human still uses Claude Code's native CLI. `examples/ten_turn_memory.py` runs a 10-turn Python loop with one Claude Code session ID, then prints `/context` output to verify context accounting.

## Engine Boundary

`engine/` is the embedded local code-agent runtime. The Python package should treat it as an implementation detail and interact through `engine/scripts/run-local.mjs` or the `claude-local` command. Avoid modifying `engine/src/` unless there is no external workaround.

Claude Code's built-in context, tool, and skill mechanisms are reused directly. Freeecode only wraps external control surfaces such as input, output, system prompts, local command tools, permissions, and working directory.
