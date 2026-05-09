---
name: problem-framing
description: Frame a mathematical modeling problem before solving. Use when starting or resuming a modeling contest workflow to identify the task type, core decision object, constraints, outputs, fragile assumptions, candidate routes, and minimal gate tests before committing to a main model.
---

# Problem Framing

Use this skill before freezing a modeling route or starting large-scale implementation.

## Required Output

Write or update the project framing record, usually `MODEL_SELECTION.md` or a dedicated framing section. Include:

1. **Task type**: prediction, optimization, evaluation, classification, mechanism/physics, simulation, scheduling, or mixed.
2. **Core decision object**: what the final answer must decide, rank, predict, optimize, or recommend.
3. **Expected deliverables**: tables, JSON, xlsx, figures, paper claims, route plans, or recommendations required by the problem.
4. **Critical assumptions**: the 3 assumptions most likely to invalidate the whole solution if wrong.
5. **Main-route candidates**: at least 2, preferably 3, plausible high-level solution routes.
6. **Failure conditions**: for each route, state when it would fail.
7. **Minimal gate test**: a small Q1-like or synthetic test that can reject a bad route early.

## Decision Rule

Do not let a model become `champion` unless the framing record explains:

- why the route matches the task type,
- what it optimizes or explains,
- what evidence would falsify it,
- which problem requirement it directly serves.

## Anti-Patterns

- Starting with a familiar model before identifying the decision object.
- Treating exploratory analysis as the final modeling goal.
- Comparing many algorithms without stating the problem's core tradeoff.
- Ignoring the one assumption that could make every later result wrong.
