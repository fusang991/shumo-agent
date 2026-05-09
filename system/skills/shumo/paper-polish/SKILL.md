---
name: paper-polish
description: Polish mathematical modeling contest papers after modeling artifacts already exist. Use when Codex needs to turn verified code, JSON, xlsx, figures, and LaTeX sections into a concise, judge-friendly paper; improve abstract, assumptions, model derivation, result narrative, figure/table captions, conclusion, and consistency without inventing unverified results.
---

# Paper Polish

Use this skill after the main modeling work has produced structured results and verification artifacts.

## Workflow

0. Invoke `contest-color-figures` before polishing or selecting paper figures. Colorful figures are strongly encouraged; a mature contest paper should normally include at least 4 conclusion-bearing colorful figures when verified data supports them.

1. Read the current paper entry point, section files, latest `scoreboard.json`, model selection report, key result JSON, and consistency reports.
2. Identify the paper's main line:
   - problem goal
   - core modeling idea
   - final model per question
   - strongest validation evidence
   - explicit limitations
3. Rewrite paper prose to prefer contest-paper language:
   - replace process logs and round references with modeling rationale
   - replace script names with method names unless a reproducibility appendix needs them
   - state assumptions before formulas
   - state why a model was chosen and why alternatives were rejected
   - keep limitations visible but not self-defeating
4. Tighten abstract and conclusion:
   - include one sentence for method
   - include key numeric results
   - include validation evidence
   - avoid claiming "optimal" unless a search range and validation support it
5. Improve figures and tables:
   - apply `contest-color-figures` checks to every paper figure
   - every figure/table needs a conclusion-bearing caption
   - tables should compare models or summarize final decisions, not dump logs
   - repeated numbers must match JSON/xlsx/paper consistency reports
   - prefer clear color figures when they make scenarios, model comparisons, sensitivity ranges, spatial patterns, or time trends easier to judge
   - color choices must remain readable in grayscale or print; use labels, markers, line styles, or facets when color alone is insufficient
   - remove figures that are decorative, unverifiable, or not referenced by the result narrative
6. Run or update consistency checks after edits:
   - LaTeX compile
   - paper-vs-JSON numeric check
   - xlsx-vs-JSON check when xlsx changed

## Do Not

- Do not invent new numerical results.
- Do not hide failed models; compress them into a model-selection paragraph or table.
- Do not describe long-run agent rounds in the final contest paper.
- Do not over-polish away important uncertainty such as weak prediction, censoring, or small sample size.
