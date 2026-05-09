# Shumo Agent

Shumo Agent is a full stack mathematical-modeling code agent. It combines three layers:

- `src/engine/`: the embedded Claude Code runtime. Treat this as the low-level engine and keep it as close to upstream as possible.
- `src/freeecode/`: the Python launcher and glue layer. It configures model API settings, injects prompts, syncs skills, and starts the local engine.
- `src/shumo_agent/`: the mathematical-modeling backend. It contains deterministic workflow code, problem parsing, solvers, validation helpers, paper tooling, and project-specific CLI utilities.

The repository is organized so the final product is visible from the root: source code in `src/`, all runtime and batch configuration in `config/`, previous modeling runs in `examples/`, and the active competition workspace in `competition/`.

## Layout

```text
src/
  engine/          # Local Claude Code engine layer
  freeecode/       # Python launcher, API config, skill sync, CLI bridge
  shumo_agent/     # Mathematical-modeling agent code

config/
  api/             # API provider templates
  prompts/         # Long-run and paper-optimization prompts
  runtime/         # Runnable Freeecode YAML configs
  skills/          # Skill sets synced into Claude Code
  system/          # System prompt / CLAUDE.md templates
  templates/       # Paper and submission templates
  batch/           # Unified 10-segment batch runner and batch profiles

competition/
  current/         # Active problem, generated models, outputs, paper, logs
  rules-*.pdf      # Competition rules and formatting references

examples/
  shumo_agent/     # Historical CUMCM examples, tests, and previous run artifacts
```

## Configure

Set your API key in the environment. The default long-run configs use DeepSeek:

```powershell
$env:deepseek_api="your-key"
```

Provider, base URL, model, skill root, prompt file, engine path, and working directory live in `config/runtime/*.yaml`. API examples live in `config/api/`.

The active competition workspace is `competition/current/`. Put the problem PDF, attachments, converted Markdown, generated scripts, results, paper, and batch logs there. Historical runs stay under `examples/`.

## Run The Current Full Stack Agent

Dry-run the launch command without calling the model:

```powershell
uv run freeecode --config .\config\runtime\mcm2026b.longrun.yaml --dry-run
```

Run one 10-round segment:

```powershell
uv run freeecode --config .\config\runtime\mcm2026b.longrun.yaml
```

Run the 10-segment / 100-session batch:

```powershell
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1
```

The default batch profile is `config/batch/mcm2026b.longrun.json`: 10 segments, each segment runs one 10-session Freeecode launch. To reuse the same script for another problem, change only the batch profile filename:

```powershell
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1 -ConfigFile .\config\batch\c100.longrun.json
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1 -ConfigFile .\config\batch\d.longrun.json
```

The current batch writes logs under `competition/current/outputs/mcm2026b_longrun/batch_logs/`.

## Python API

Use Freeecode directly from Python:

```python
from freeecode import AgentContext, FreeecodeAgent

agent = FreeecodeAgent(
    name="shumo-planner",
    system_prompt="You are a mathematical-modeling agent. Return concise plans.",
)

result = agent.run(
    "Read the current competition workspace and propose the next modeling step.",
    context=AgentContext(cwd="."),
)
print(result.output)
```

## Document Conversion

Install the optional conversion dependencies, then convert PDF/Excel/Word/PPT inputs through MarkItDown:

```powershell
uv sync --extra convert
uv run freeecode-markitdown .\competition\current\2026_MCM_Problem_B.pdf --output .\competition\current\problem.md --overwrite
```

## Engine Boundary

`src/engine/` is the embedded local code-agent runtime. Freeecode should interact with it through `src/engine/scripts/run-local.mjs` and configuration files. Avoid modifying `src/engine/src/` unless there is no external workaround.

## Historical Examples

`examples/shumo_agent/` keeps the earlier CUMCM workspace, tests, old competition folders, and previous outputs. Those examples are useful for regression checks and prompt design, but the root-level `competition/current/` directory is the active agent workspace for new runs.
