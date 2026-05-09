# Shumo Agent Workspace Rules

This repository is a full stack mathematical-modeling agent workspace.

## Architecture

- `src/engine/`: embedded Claude Code runtime. Do not modify internal engine source unless startup is blocked and there is no wrapper/config workaround.
- `src/freeecode/`: Python launcher and glue layer for API config, prompt injection, skill sync, and engine startup.
- `src/shumo_agent/`: mathematical-modeling agent code, deterministic helpers, solvers, validators, and paper tooling.
- `config/`: runtime YAML, prompt templates, skill sets, API templates, system prompt templates, and paper templates.
- `competition/current/`: active competition workspace and final agent outputs.
- `examples/`: historical modeling runs and regression examples.

## Working Rules

For modeling work, use the active competition directory first. Convert PDFs and spreadsheets to auditable Markdown or intermediate data before deriving models. Every autonomous round should follow:

1. Inspect current problem state, code, results, paper, and unresolved issues.
2. Plan the concrete work for this round.
3. Implement code, data processing, validation, paper, or documentation changes.
4. Verify with scripts, tests, numerical checks, compilation, or consistency checks.
5. Summarize completed work, remaining risk, and the next round.

Do not wait for confirmation during configured non-interactive long-run sessions unless the next action is destructive or irreversible.

## Document Conversion

Preferred:

```powershell
freeecode-markitdown <input> --output <output.md> --overwrite
```

Source-tree fallback:

```powershell
python .\src\freeecode\tools\markitdown_cli.py <input> --output <output.md> --overwrite
```
