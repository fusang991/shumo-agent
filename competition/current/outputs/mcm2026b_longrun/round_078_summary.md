# Round 78 Summary — MCM 2026 Problem B

> **Phase**: Segment 9, Round 3 of 10
> **Focus**: ISRU asymmetry — different ISRU fractions by transport mode
> **Result**: **SE dominates 100% of asymmetric scenarios — identical-ISRU assumption is NOT a vulnerability**

## 1. Understand
- Current model assumes identical ISRU fraction for all transport modes
- In reality, SE (high throughput, low $/t) could support higher ISRU, while rocket (low throughput, high $/t) would ship finished goods (lower ISRU)

## 2. Plan
- Test 7 discrete asymmetric scenarios
- Run 10,000 Monte Carlo random (SE_ISRU, Rocket_ISRU) pairs
- Check hybrid optimum under asymmetry

## 3. Implement
- Created `round078_isru_asymmetry.py` — full asymmetric ISRU analysis

## 4. Verify

| Scenario | SE ISRU | R ISRU | SE yr | R yr | SE $T | R $T | SE dom |
|----------|:------:|:------:|:----:|:----:|:----:|:----:|:------:|
| Symmetric (70/70) | 70% | 70% | 58 | 604 | 7.2 | 60.0 | ✅ |
| SE-advantage (80/60) | 80% | 60% | 40 | 804 | 4.8 | 80.0 | ✅ |
| Rocket-advantage (60/80) | 60% | 80% | 77 | 403 | 9.6 | 40.0 | ✅ |
| Extreme (85/0) | 85% | 0% | 30 | 2007 | 3.6 | 200.0 | ✅ |
| No ISRU | 0% | 0% | 189 | 2007 | 24.0 | 200.0 | ✅ |
| **Monte Carlo (10K)** | 0-85% | 0-85% | — | — | — | — | **100%** |

**Key finding**: Rocket can NEVER achieve timeline parity with SE under any ISRU allocation. The throughput ratio (10.8x) requires rocket ISRU ≥ 90.7% even at SE ISRU = 0% — impossible within the 85% physical limit.

## 5. Summary
ISRU allocation asymmetry does not change the strategic ranking. Added brief note to Section 4 of the paper. The recommendation (SE + Moderate ISRU) is robust to ISRU asymmetry.

**Next round (79)**: Environmental metric expansion — quantify O₃, noise, space debris, land use.
