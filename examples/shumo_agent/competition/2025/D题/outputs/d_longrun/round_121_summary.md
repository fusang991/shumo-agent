# Round 121 Summary — Deep Verification Sweep

## Round Context
- **Global round**: 121
- **Block**: 47 (Modeling: Pre-Submission Integrity)
- **Previous**: R120 — 5-round checkpoint (CONTINUE)
- **Type**: modeling (deep verification)

## What Was Done

| Activity | Outcome |
|----------|---------|
| Brainstorming | Full-stack deep verification plan adopted |
| Full pipeline rerun | ✅ All 4 questions, both mines, complete |
| Verification suite (82 checks) | ✅ **82/82** all passed |
| Reproducibility check (28 checks) | ✅ **28/28** all passed |
| Submission audit (74 checks) | ✅ **74/74** all passed (0 warnings) |
| LaTeX compilation (xelatex) | ✅ **22 pages**, clean |

## Key Pipeline Results

| Metric | M1 (Flat) | M2 (3D) |
|:-------|:---------:|:-------:|
| Q1 max arrival (min) | 3117.51 | 4048.50 |
| Q1 mean arrival (min) | 1185.39 | 1355.14 |
| Gravity effect | — | +29.86% |
| Q3 max arrival (min) | 3046.97 | 4048.50 |
| Escape time range (min) | 11.23-16.94 | 11.26-16.97 |
| Water safety (min SF) | 79.22 min | 25.83 min |

## Model Status
All 4 questions remain **frozen** (unchanged for 100+ rounds).

## Files Verified
- 8 xlsx output files (result1-1 through result4-2) — all exist, format-compliant
- Pipeline_results.json — consistent with xlsx
- Paper PDF (22 pages) — compiles clean
- All challenger model outputs — consistent with champion conclusions

## Next
Round 122: Block summary + scoreboard finalization + handoff to Block 48.
