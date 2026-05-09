---
name: adversarial-judge
description: Critically attack a mathematical modeling solution from an adversarial contest-judge perspective. Use at stage gates or before continuing a long run to find wrong assumptions, simpler alternatives, unsupported strong claims, objective-function gaps, data leakage, overfitting, and problem requirements that were bypassed.
---

# Adversarial Judge

Use this skill at least once per 5-10 modeling rounds, before freezing models, and before final submission.

## Required Questions

Answer these directly:

1. If the current solution is wrong, what is the most likely reason?
2. Which assumption is the foundation stone, and has it been tested?
3. Is there a simpler model that explains the same result?
4. Is any result only sample-specific, search-specific, or threshold-specific?
5. Did the solution optimize the actual decision objective, or only analyze related variables?
6. Did it skip any required output format, xlsx field, unit, constraint, or problem subquestion?
7. Are any claims such as "optimal", "infeasible", "robust", "significant", or "clinical decision" unsupported?

## Required Verdict

Produce:

- `continue`: current route is acceptable,
- `revise`: route is plausible but needs fixes,
- `block`: current route should not proceed until a listed issue is fixed.

For every `revise` or `block`, list:

- blocking issue,
- evidence,
- concrete next action,
- file or artifact that should record the fix.

## Standards

- Prefer falsification over praise.
- Do not accept file existence as validation.
- Penalize unclear objective functions.
- Penalize model complexity that does not change decisions.
- Reward honest negative findings when they improve route choice.
