# Round 116 Summary — Deep Verification Sweep

## Round Context
- **Global round**: 116
- **Block**: 45 (Modeling: Deep Integrity)
- **Previous**: R115 — 5-round checkpoint (CONTINUE)
- **Type**: modeling

## What Was Done

| Activity | Outcome |
|----------|---------|
| Verification suite (82 checks) | ✅ 82/82 all passed |
| Reproducibility check (28 checks) | ✅ 28/28 all passed |
| Submission audit (74 checks) | ✅ 74/74 all passed (0 warnings) |
| LaTeX compilation (xelatex) | ✅ 22 pages, clean |

## Key Verification Results

| Metric | M1 (Flat) | M2 (3D) |
|:-------|:---------:|:-------:|
| Q1 max arrival (min) | 3117.51 | 4048.50 |
| Q1 mean arrival (min) | 1185.39 | 1355.14 |
| Gravity effect | — | +29.86% |
| Q3 max arrival (min) | 3046.97 | 4048.50 |
| Escape time range (min) | 1.00-3.67 | 1.00-3.61 |
| Water safety (min SF) | 79.22 min | 25.83 min |
| R2 upper bound (max, min) | 9006.05 | 8952.76 |
| Manning gravity effect | — | [3.5%, 6.1%] |
| Monotonicity violations | 0/975 | 0/975 |

## Challenger Model Status
- **R2**: Rejected (2.89x too conservative, used as upper bound)
- **Manning**: Challenger (R3 is safe-side; Manning gravity [3.5%, 6.1%])
- **Cascade flood**: Challenger (direction-constrained; R3 is safe-side)
- **Gas dispersion**: Challenger (7 scenarios, all workers safe)
- **PSA**: Challenger framework (5000 MC, P(safe)=1.0, min SF=3.12x)
- **Combined worst-case**: Challenger (water+gas, no new failure modes)

## Model Status
All 4 questions remain **frozen** (unchanged for 100+ rounds).

## Files Verified
- 8 xlsx output files (result1-1 through result4-2) — all exist, format-compliant
- Pipeline_results.json — consistent with xlsx
- Paper PDF (22 pages) — numerical values match source data
- All challenger model outputs — consistent with champion conclusions

## Next
Round 117: Block summary + scoreboard finalization + handoff.
