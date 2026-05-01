# Shumo Agent Example

This directory is a full mathematical-modeling agent example migrated from the standalone `shumo` project. It is intentionally larger than the small examples in `examples/` because it is meant to test Freeecode in a realistic project with data, solver code, paper generation, tests, and CLI tools.

## What It Contains

- `competition/`: 2025 modeling problem assets and local generated artifacts.
- `src/shumo_agent/`: LangGraph baseline workflow, solver, paper builder, and project CLI tools.
- `tests/`: regression tests for solver, workflow, LLM fallback behavior, and CLI wrappers.
- `docs/plan/phase1.md`: current baseline plan and known gaps.

The current direction is:

```text
Freeecode = long-context code agent and decision layer
shumo_agent = deterministic domain backend and CLI tool surface
```

## Install

From this directory:

```powershell
uv sync --dev
```

Optional document conversion tools use Microsoft MarkItDown:

```powershell
uv sync --dev --extra convert
```

If PyPI/proxy access is unavailable, the main project still installs and tests without `.[convert]`; only actual file conversion will fail with a clear missing-dependency message.

## Run

```powershell
uv run python -m shumo_agent.runner --year 2025 --problem B题
```

Expected successful summary:

```json
{
  "run_status": "compiled",
  "errors": []
}
```

## Test

```powershell
uv run pytest -q
```

## CLI Tools For Freeecode

This example exposes internal project tools as command-line programs:

```powershell
uv run file_to_markdown --help
uv run pdf_to_markdown --help
```

Example conversion:

```powershell
uv run pdf_to_markdown --input competition/2025/B题/B题.pdf --output competition/2025/B题/problem.md --overwrite
```

The Freeecode tool configuration helper is:

```python
from shumo_agent.freeecode_tools import build_freeecode_tools

tools = build_freeecode_tools()
```

## Phase 2 Freeecode Launcher

The autonomous Claude Code workflow for this shumo project is configured locally in this directory:

- `freeecode.config.yaml`: model/runtime settings, automatic cycle count, and initial prompt.
- `CLAUDE.md`: mathematical-modeling workflow rules.
- `skills/shumo/SKILL.md`: project-local Claude Code skill source.
- `prompts/phase2/default_cycle.txt`: default auto-cycle prompt. Copy this file to create prompt variants, then point `runtime.initial_prompt_file` in `freeecode.config.yaml` at the variant you want to test.
- `phase2/freeecode.py`: launcher script that imports the root Freeecode package but uses this directory as the project cwd.

Run it from `phase2/`:

```powershell
$env:deepseek_api="your-key"
uv run python .\freeecode.py
```

For a long A题 exploration cycle, keep the default B题-oriented config untouched and run the separate 30-round experiment config from `examples/shumo_agent/`:

```powershell
uv run .\phase2\freeecode.py --config .\freeecode.a30.config.yaml
```

If an earlier A题 run may have locked onto the wrong physical assumptions, use the model-selection variant instead. It keeps old outputs for comparison and forces Freeecode to compare motion assumptions, shielding criteria, and optimization strategies before accepting final results:

```powershell
uv run .\phase2\freeecode.py --config .\freeecode.a30.model-selection.config.yaml
```

The shumo project syncs local copies of the `using-superpowers` and `brainstorming` skills. The A题 30-round prompts require every loop to invoke `brainstorming` before selecting a model, writing code, or updating the paper.

The default API provider for this example is DeepSeek's Anthropic-compatible API with `deepseek-v4-flash`. Freeecode reads the key from `deepseek_api`, first from the current process environment and then, on Windows, from the persisted user/system environment variables. The resolved value is passed to the Claude Code child process without writing the key into `claude-code.local.json`.

If the key is missing, Freeecode exits before starting Claude Code and prints the expected environment variable. Without that preflight, Claude Code reports `Not logged in · Please run /login`, which means the API key did not reach the engine process.

Use it from a Freeecode agent:

```python
from freeecode import AgentContext, FreeecodeAgent
from shumo_agent.freeecode_tools import build_freeecode_tools

agent = FreeecodeAgent(
    name="shumo-agent",
    tools=build_freeecode_tools(),
)

result = agent.run(
    "检查 B题 当前题面和结果产物，给出下一步建模改进建议。",
    context=AgentContext(cwd="."),
)
print(result.output)
```

## Notes

- This example preserves generated artifacts locally for debugging, but its `.gitignore` excludes common generated outputs.
- The standalone source project remains at `D:\桌面\project\shumo`; this directory is a copied example snapshot for Freeecode integration work.
