---
name: judge-review
description: Review mathematical modeling contest papers and generated artifacts from a contest judge's perspective. Use when Codex needs to find score-limiting issues, overclaims, weak assumptions, missing validation, unclear model choices, inconsistent numbers, poor figures/tables, or paper narrative problems before final submission.
---

# Judge Review

Use this skill as a critical review pass after modeling and paper drafting.

## Review Order

1. Read the problem statement summary, final paper, model selection record, latest scoreboard, and consistency reports.
2. Score the paper on contest-facing dimensions:
   - problem understanding and assumptions
   - model appropriateness
   - solution completeness for every question
   - validation and robustness
   - result clarity and reproducibility
   - paper organization and writing
3. Lead with blocking findings. For each finding include:
   - location
   - why a judge would penalize it
   - severity: blocking, major, minor
   - concrete fix
4. Audit strong claims:
   - "optimal"
   - "significant"
   - "robust"
   - "unavailable/impossible"
   - "proved"
   Require evidence from search ranges, tests, confidence intervals, or cross-model comparison.
5. Check whether the final paper hides important caveats or over-explains implementation logs.
6. End with a prioritized revision plan:
   - must fix before submission
   - should fix if time allows
   - optional polish

## Review Standards

- Prefer concise, actionable criticism over praise.
- Do not accept file existence as validation.
- Penalize inconsistent numbers even when the modeling is otherwise strong.
- Penalize unexplained black-box models when simpler validated models exist.
- Reward honest negative findings when they improve model choice.
