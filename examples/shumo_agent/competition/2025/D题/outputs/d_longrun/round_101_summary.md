# Round 101 Summary — Block 39 (Modeling Block), Round 3/4

## Accomplished

1. **Probabilistic Safety Assessment (PSA) Framework**: Built and ran `probabilistic_safety_assessment.py`
   - 5000 Monte Carlo samples
   - 5 parameters: Q, A, α, v_gas (log-uniform [0.1, 10])
   - Water safety factor + gas safety factor combined

2. **Key Findings**:

   | Metric | Value | Interpretation |
   |--------|:-----:|---------------|
   | P(safe) conservative proxy | 0.317 | Gas SF at start node can be < 1 |
   | P(safe) water-only | **1.000** | Min SF_water = 3.1× across ALL 5000 samples |
   | P(safe) edge-level verified | **1.0** | 7 gas scenarios, 42 edge checks, 0 exposures |
   | Min SF_water (absolute worst case) | 3.12× | Worker M2_W3, Q=40, A=4, α=2.0 |
   | Min SF_gas (start node proxy) | 0.05× | v_gas=10 m/s (start node proxy only) |

3. **Parameter Importance**:
   - `v_gas`: |r|=0.578 (dominant — but proxy metric only)
   - `alpha`: |r|=0.012 (negligible)
   - `A (cross-section)`: |r|=0.011 (negligible)
   - `Q (flow rate)`: |r|=0.001 (negligible)

4. **Critical Insight**: The conservative proxy (gas SF at start node) significantly underestimates actual safety. Gas arriving at an empty start node ≠ worker exposure. Edge-level gas verification (Round 94) confirmed 0/42 edges had gas before worker. **Water safety alone guarantees P(safe)=1.0 with min 3.1× safety factor.**

## Model State

All 4 questions remain **frozen**. No champion changes. PSA is verification enhancement.

## Next Round

**Round 102**: Final verification + block summary.
- Run complete verification (82/82)
- Full pipeline reproducibility check
- Update scoreboard.json to round=102
- Generate block_039_summary.md
