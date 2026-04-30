---
name: shumo
description: Use for mathematical-modeling competition projects with problem statements, attachments, modeling code, validation, and LaTeX paper writing.
---

# Shumo Competition Workflow

Use this skill when the project contains mathematical-modeling competition materials such as `competition/`, `src/`, `template/`, problem PDFs, spreadsheets, or paper templates.

## Small Cycle And Loop Semantics

When Freeecode asks for `{cycle_rounds}` loops, treat that as `{cycle_rounds}` complete closed loops, not as a list of high-level phases. Each loop must finish all five steps below before the next loop starts:

1. Understand the current project state: inspect relevant code, data, paper files, generated results, plans, and unfinished work.
2. Make a concrete plan for this loop: state the target, files likely to change, validation method, and expected output.
3. Execute the plan: edit code, paper, data-processing scripts, figures, or configuration as needed.
4. Evaluate and verify: run tests, scripts, LaTeX compilation, numerical checks, or consistency checks relevant to the loop.
5. Summarize this loop: report what changed, what passed or failed, the current project state, what is complete, what remains incomplete, and what the next loop should do.

Only after step 5 of loop 1 should loop 2 begin; only after step 5 of loop 2 should loop 3 begin.

## Mathematical Modeling Workflow

Within each loop, work autonomously through this cycle:

1. Inspect the project instructions, problem files, data attachments, existing code, and templates.
2. Convert unreadable source documents to Markdown with the MarkItDown CLI when needed.
3. Extract the mathematical task, assumptions, variables, constraints, objectives, and expected outputs.
4. Create a concise plan that connects modeling choices to validation and paper sections.
5. Implement modeling, data processing, visualization, and LaTeX changes in the project files.
6. Run checks such as tests, scripts, numerical sanity checks, plots, and LaTeX compilation when available.
7. Evaluate the result and choose the next action without waiting for manual approval unless the action is destructive or irreversible.

## MarkItDown Tool

Use Bash to run one of these commands when source files need conversion:

```powershell
freeecode-markitdown <input> --output <output.md> --overwrite
python ..\..\freeecode\tools\markitdown_cli.py <input> --output <output.md> --overwrite
```

Choose the Markdown output location based on the project. Keep converted files close enough to the source that later readers can audit the workflow.

## Modeling Discipline

- Preserve original competition assets.
- Keep generated intermediate files clearly named.
- Prefer reproducible scripts over manual calculations.
- Treat every model result as untrusted until it has been validated numerically, visually, or by tests.
- Keep paper claims aligned with actual code outputs and data.
