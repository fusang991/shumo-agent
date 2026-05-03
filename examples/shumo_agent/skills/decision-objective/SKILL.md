---
name: decision-objective
description: Define the objective function, scoring rule, utility function, loss function, constraint set, or decision criterion for a mathematical modeling problem. Use when a contest solution risks becoming descriptive analysis instead of an actionable model.
---

# Decision Objective

Use this skill before selecting or freezing a final model, and again before writing the final paper.

## Required Output

For each problem or subproblem, define one of:

- an objective function,
- a loss or risk function,
- a scoring/index formula,
- an optimization criterion,
- a feasibility rule,
- a decision threshold with a cost/risk interpretation.

If a fully numeric objective is impossible, write a defensible qualitative criterion and explain why.

## Template

```text
Decision object:
Candidate actions/outputs:
Objective/criterion:
Constraints:
Critical parameters:
Why this criterion matches the problem statement:
How sensitivity will be checked:
How the paper will explain the decision:
```

## Gate

A `champion` model cannot be frozen until its final output is tied to the objective or decision criterion.

If the result uses an empirical threshold, percentile, weight, or penalty parameter, record:

- chosen value,
- tested range,
- effect on recommendations,
- why the selected value is acceptable.

## Anti-Patterns

- Reporting a high fit metric without connecting it to the final decision.
- Choosing thresholds because they look reasonable but never scanning alternatives.
- Optimizing one metric while the problem asks for a risk tradeoff.
- Presenting descriptive statistics as a recommendation.
