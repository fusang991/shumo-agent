# Human CLI Input

Human-facing Freeecode usage intentionally keeps Claude Code's native CLI.

```powershell
claude-local
```

For one-shot CLI prompts:

```powershell
claude-local -p "只回复 OK"
```

Python APIs such as `FreeecodeAgent.run(...)` are for workflow/node input, where one agent or automation step passes output into Freeecode.
