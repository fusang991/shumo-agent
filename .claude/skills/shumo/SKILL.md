---
name: shumo
description: Use for mathematical-modeling competition projects with problem statements, attachments, modeling code, validation, and LaTeX paper writing.
---

# Shumo Competition Workflow

Use this skill when the project contains mathematical-modeling competition materials such as `competition/`, `src/`, `template/`, problem PDFs, spreadsheets, or paper templates.

## Small Cycle And Loop Semantics

When Freeecode asks for `{cycle_rounds}` loops, treat that as `{cycle_rounds}` complete closed loops, not as a list of high-level phases. Each loop must finish all six steps below before the next loop starts:

0. Invoke the `brainstorming` skill for this loop before selecting a model, plan, or implementation path. Use it to compare assumptions, alternatives, risks, and validation gates for the loop. Record the brainstorming outcome in the loop summary.
1. Understand the current project state: inspect relevant code, data, paper files, generated results, plans, and unfinished work.
2. Make a concrete plan for this loop: state the target, files likely to change, validation method, and expected output.
3. Execute the plan: edit code, paper, data-processing scripts, figures, or configuration as needed.
4. Evaluate and verify: run tests, scripts, LaTeX compilation, numerical checks, or consistency checks relevant to the loop.
5. Summarize this loop: report what changed, what passed or failed, the current project state, what is complete, what remains incomplete, and what the next loop should do.

Only after step 5 of loop 1 should loop 2 begin; only after step 5 of loop 2 should loop 3 begin.

## Mathematical Modeling Workflow

Within each loop, work autonomously through this cycle:

1. Invoke `using-superpowers` if it has not already been invoked in the session, then invoke `brainstorming` for the current loop.
2. Invoke `problem-framing` when starting a new problem, changing route, or before freezing a model.
3. Invoke `decision-objective` before a model is allowed to become `champion` or `frozen`.
4. Inspect the project instructions, problem files, data attachments, existing code, and templates.
5. Convert unreadable source documents to Markdown with the MarkItDown CLI when needed.
6. Extract the mathematical task, assumptions, variables, constraints, objectives, and expected outputs.
7. Compare at least two plausible modeling or optimization alternatives before choosing the loop plan.
8. Create a concise plan that connects modeling choices to validation and paper sections.
9. Implement modeling, data processing, visualization, and LaTeX changes in the project files. Invoke `contest-color-figures` when generating or selecting paper figures, summary-sheet visuals, scenario comparisons, sensitivity plots, timelines, spatial/network figures, or other colorful contest-paper graphics.
10. Run checks such as tests, scripts, numerical sanity checks, plots, and LaTeX compilation when available.
11. Invoke `adversarial-judge` at stage gates or whenever a route is about to be frozen.
12. Invoke `paper-storyline` when writing or reorganizing the paper.
13. Evaluate the result and choose the next action without waiting for manual approval unless the action is destructive or irreversible.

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
- Maintain a single `champion` model per question; other models are challengers or rejected alternatives unless a documented switch occurs.
- Strong claims such as "optimal", "infeasible", "robust", "significant", "diagnostic", or "clinically actionable" require recorded evidence and scope limits.

## 图表与可视化规范

- 生成或审查论文彩图时调用 `contest-color-figures` skill。
- 数模论文优先使用能承载结论的彩色图表；当结果可以用图更快说明时，不要只堆文字或表格。
- 颜色用于区分模型、场景、阶段、风险等级或空间区域，不能只做装饰。
- 每张图必须来自可复现脚本，并保存到当前赛题的 `outputs/` 或 `paper/` 相关目录。
- 优先使用色盲友好、高对比度、打印后仍可读的配色；不要让结论只依赖颜色，必要时同时使用线型、标记、标签或分面。
- 图中必须有清楚的变量名、单位、图例和坐标含义；论文 caption 要直接写出这张图支持的结论。
- 不要为了“好看”生成无法解释、无数据来源或与论文结论无关的图。
