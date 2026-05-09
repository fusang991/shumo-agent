# Round 12 Summary (Global Round 12) — MCM 2026 Problem B

## What Was Done

### Brainstorming
- **Option A (adopted)**: ISRU literature review + cost model refinement (escalation, S-curve, volume discount)
- **Option B**: Cost model only (rejected — paper needs literature citations for ISRU assumption)
- **Option C**: Paper first (rejected — need refined numbers first)

### 1. ISRU Literature Review
**File**: `outputs/mcm2026b_longrun/isru_literature_review.md`

Comprehensive literature support for the Moderate ISRU (70%) assumption:

| Component | Our Assumption | Literature Evidence | Confidence |
|:---------:|:--------------:|:-------------------:|:----------:|
| Structural (80%) | Regolith 3D printing | TRL 5-6 (ESA D-Shape, NASA sintering) | **High** |
| Life Support (60%) | Lunar water ice | Confirmed by LCROSS, Chandrayaan-1, LRO | **High** |
| Equipment (10%) | 3D printed tools | TRL 3-4 | **Medium** |
| Propellant (60%) | Lunar O2 + H2 | TRL 4-5 | **Medium** |

**Key citations**: NASA ISRU Roadmap (50-80% reduction by 2040), ESA Lunar Resources Utilisation, multiple water ice confirmations.

### 2. Cost/Timeline Model Refinement
**Script**: `round012_cost_refinement.py`

| Metric | Before | After (Refined) | Change |
|--------|:-----:|:---------------:|:------:|
| SE timeline (instant) | 58 yr | — | — |
| SE timeline (S-curve) | — | 60 yr | +2 yr |
| SE cost (nominal) | $7.20T | $7.20T | — |
| SE cost (escalated @2%) | — | $13.98T | +94.1% |
| Rocket timeline | 241 yr (uniform) | 603 yr (site-specific) | +150% |
| Rocket cost/ton | $2,000,000 | $1,841,125 (volume disc.) | -7.9% |

**S-curve sensitivity**: fast ramp: 59yr, moderate: 60yr, slow: 62yr, linear: 60yr.

## Verification
✅ **7/7 checks passed**

## Key Findings
1. ISRU 70% is **well-supported** by NASA/ESA literature — champion assumption is credible
2. S-curve ramp-up has **minimal impact** (+2 yr) on elevator timeline
3. Cost escalation doubles the real cost of the elevator campaign over 60 years
4. Volume discount for rockets is small (-7.9%) — doesn't change the champion ranking
5. **Space Elevator champion conclusion is robust** to all refinements

## Next Round (13)
- Fill LaTeX paper sections with actual results data
- Generate comparison tables and figures
- Create result tables for each model section
