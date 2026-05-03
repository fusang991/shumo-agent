---
name: paper-storyline
description: Build and maintain the contest-paper narrative for a mathematical modeling solution. Use when turning modeling artifacts into a judge-friendly paper with a clear core difficulty, key insight, champion model per question, validation evidence, final numbers, limitations, and content to move to appendix.
---

# Paper Storyline

Use this skill during paper optimization and after major model-selection changes.

## Required Artifact

Create or update `PAPER_STORYLINE.md` near the problem directory or paper directory.

## Required Sections

1. **Core difficulty**: the one-sentence difficulty the whole paper solves.
2. **Key modeling insight**: why the selected route is natural for this difficulty.
3. **Champion per question**: final model, one-sentence adoption reason, and rejected alternatives.
4. **Decision objective**: the criterion that converts model outputs into recommendations.
5. **Top results**: the 5-7 numbers or conclusions the abstract and conclusion must emphasize.
6. **Validation spine**: the strongest evidence for each champion model.
7. **Known limitations**: honest caveats that should remain visible.
8. **Move to appendix**: implementation logs, oversized tables, weak side experiments, and repeated validation details.
9. **Do not say**: overclaims, clinical/engineering claims beyond evidence, or agent/process language.

## Paper Gate

Before finalizing a paper section, check whether it serves one of:

- core difficulty,
- key insight,
- champion model,
- decision objective,
- top result,
- validation spine,
- limitation.

If not, compress it, move it to appendix, or delete it.

## Anti-Patterns

- Writing the paper in chronological agent-run order.
- Listing every model tried instead of explaining the champion route.
- Repeating numbers across abstract, results, and conclusion without purpose.
- Hiding limitations or over-explaining implementation details.
