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
conda run -n pytorch python -m pip install -e .[dev] --no-build-isolation
```

Optional document conversion tools use Microsoft MarkItDown:

```powershell
conda run -n pytorch python -m pip install -e .[convert] --no-build-isolation
```

If PyPI/proxy access is unavailable, the main project still installs and tests without `.[convert]`; only actual file conversion will fail with a clear missing-dependency message.

## Run

```powershell
conda run -n pytorch python -m shumo_agent.runner --year 2025 --problem B题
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
conda run -n pytorch python -m pytest -q
```

## CLI Tools For Freeecode

This example exposes internal project tools as command-line programs:

```powershell
conda run -n pytorch file_to_markdown --help
conda run -n pytorch pdf_to_markdown --help
```

Example conversion:

```powershell
conda run -n pytorch pdf_to_markdown --input competition/2025/B题/B题.pdf --output competition/2025/B题/problem.md --overwrite
```

The Freeecode tool configuration helper is:

```python
from shumo_agent.freeecode_tools import build_freeecode_tools

tools = build_freeecode_tools()
```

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
