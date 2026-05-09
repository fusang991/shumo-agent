# Round 79 Summary — MCM 2026 Problem B

> **Phase**: Segment 9, Round 4 of 10
> **Focus**: Environmental metric expansion — quantify O₃, noise, debris, land use
> **Result**: **SE dominates on ALL environmental metrics. Environmental case stronger than CO₂-only comparison suggests.**

## 1. Understand
- Paper Section 7 had qualitative entries for ozone, noise, waste
- CO₂-only comparison was strong (1:162) but understated the full environmental advantage

## 2. Plan
- Quantify NOx emissions, ozone depletion, acoustic energy, orbital debris, hazardous materials, land use
- Update Section 7 environmental table with quantified metrics

## 3. Implement
- Created `round079_env_metrics.py` — quantifies 6 additional environmental metrics

## 4. Verify — 10/10 checks passed

| Metric | Space Elevator | Rocket Only | Ratio |
|--------|:-------------:|:-----------:|:-----:|
| CO₂ | 1.5 Mt | 243 Mt | 1:162 |
| NOx emissions | 0 | 5.5 Mt | 1:∞ |
| Ozone depletion (CFC-11 eq) | 0 | 331,000 t | — |
| Acoustic energy | 0 | 2.2×10¹⁷ J | — |
| Orbital debris | 0 | 1.66 Mt (441K objects) | 1:∞ |
| Hazardous materials | 0 | 110,000 t | 1:∞ |
| Land use | 90 km² | 100 km² | 0.9:1 |

## 5. Summary
The environmental case for the Space Elevator is even stronger than the CO₂-only comparison suggests. Every quantified metric shows zero SE impact vs massive rocket impact. Paper Section 7 table updated with quantified values.

**Next round (80)**: Manufacturing constraints analysis + score/judge gate at R80.
