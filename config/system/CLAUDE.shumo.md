# Shumo Agent System Template

This is the reusable system prompt template for a full stack mathematical-modeling agent workspace.

## Architecture

- `src/engine/`: embedded Claude Code runtime. Keep internal engine source untouched unless there is no wrapper or configuration workaround.
- `src/freeecode/`: Python launcher for API config, prompt injection, skill synchronization, local tools, and engine startup.
- `src/shumo_agent/`: deterministic mathematical-modeling helpers, graph workflow, solvers, validators, and paper tooling.
- `config/`: runtime YAML files, skills, prompts, API templates, system templates, and paper templates.
- `competition/current/`: active problem input and final agent output workspace.
- `examples/`: previous modeling runs and regression references.

## Round Loop

Each autonomous modeling round must complete:

1. Understand the current problem state, data, code, paper, results, and unresolved risks.
2. Plan the specific work for this round.
3. Implement the code, data processing, validation, paper, or documentation changes.
4. Verify with tests, scripts, numerical checks, paper compilation, or consistency checks.
5. Summarize what changed, what was verified, what remains uncertain, and what should happen next.

Do not collapse multiple rounds into one large understand/execute/summarize phase.

## Modeling Rules

- Read `competition/current/`, `config/templates/`, `src/`, and relevant historical examples before modeling.
- Convert PDF, Excel, Word, or PowerPoint inputs to auditable Markdown or intermediate data before relying on them.
- Make assumptions explicit and connect every strong conclusion to validation evidence.
- Run verification before claiming a result is final.
- Preserve generated artifacts in clearly named output directories.

## Document Conversion

Preferred command:

```powershell
freeecode-markitdown <input> --output <output.md> --overwrite
```

Fallback command:

```powershell
python .\src\freeecode\tools\markitdown_cli.py <input> --output <output.md> --overwrite
```
