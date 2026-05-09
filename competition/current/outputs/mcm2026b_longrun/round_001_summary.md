# Round 1 Summary — Problem Decomposition & Baseline Model

## Overview
Round 1 establishes the foundational modeling framework for MCM 2026 Problem B: all variable definitions, unit system, basic assumptions, cost/timeline formulas, and initial comparison across three transport scenarios.

## What Was Done

### 1. Problem Understanding
- Extracted full problem text from password-protected PDF using `pdftotext`
- Saved as `competition/美赛20206/problem.md` (readable Markdown)
- Identified core task: compare 3 scenarios for transporting 100M metric tons

### 2. Baseline Model (`round001_baseline_model.py`)
- Defined `ProblemConstants` and `Assumptions` dataclasses with all known inputs
- Implemented 3 scenario models:
  - **R1: Space Elevator Only** — 3 harbours × 179K t/yr
  - **R2: Rocket Only** — 10 launch sites × 100 launches/yr × 125 t/launch
  - **R3: Hybrid** — 50/50 split as initial test
- Built `verify_round1()` with 12 independent checks

### 3. Core Design Decisions (Brainstorming Round 1)

| Decision | Adopted | Rejected Alternatives |
|----------|---------|----------------------|
| Cost model | Linear rate ($/t) | Activity-based (too detailed for baseline) |
| Timeline model | Deterministic sequential | Stochastic (premature) |
| Unit system | USD, metric tons, years | |
| Rocket payload | 125 t (midpoint of 100-150) | |

### 4. Problem Framing Record
- `MODEL_SELECTION.md` created with 3 main routes, cost/timeline model candidates, risk register
- `PAPER_STORYLINE.md` created with core difficulty, key insights placeholder

### 5. Objective Function Defined
Multi-objective: minimize [cost, timeline, environmental impact] with constraints on:
- Completion within plausible planning horizon
- Annual launch rate bounded by site capacity
- Budget within plausible global expenditure

## Baseline Results

| Metric | Elevator Only | Rocket Only | Hybrid (50%) | Unit |
|--------|:-----------:|:----------:|:----------:|:----:|
| Total Cost | 2.40e+13 | 2.00e+14 | 1.12e+14 | USD |
| Completion Time | 189 | 801 | 401 | years |
| Completion Year | 2239 | 2851 | 2451 | |
| Cost per Ton | 240,000 | 2,000,000 | 1,120,000 | USD/t |
| Launches Needed | 0 | 800,000 | 400,000 | |

## Key Insight (Round 1)
**Even 3 Galactic Harbours at full capacity need ~189 years for 100M tons.** This suggests:
1. ISRU (In-Situ Resource Utilization) is necessary, not optional
2. Pure transport from Earth cannot complete within a reasonable timeframe
3. Hybrid strategies need optimization, not a fixed 50/50 split

## Verification: 12/12 ✅

All checks pass: existence, positive costs, finite timelines, cost ordering, timeline ordering.

## Gate Status: ❌ NOT PASSED (as expected for Round 1)
- Round 1-5 are specified as decomposition phase
- Blocking issues: no ISRU, no sensitivity analysis, no reliability model

## Next Round Priorities
1. **Round 2**: ISRU feasibility analysis — how much mass can be sourced from lunar material?
2. **Round 2**: Sensitivity scan on elevator capacity (±50%) and launch frequency (±50%)
3. **Round 2**: Refine cost assumptions with literature-based ranges
4. **Round 3**: Pipeline automation + hybrid optimization scan
