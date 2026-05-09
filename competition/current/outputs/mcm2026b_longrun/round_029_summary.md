# Round 29 Summary — Independent Re-Derivation + Recommendation Fix

## Global Round: 29 | Segment: 4 | Type: Verification & Fix

## What Was Done

1. **Built `round029_independent_re_derivation.py`** — standalone script that computes ALL key results from first principles without importing any existing scripts or output files. 226 lines, zero dependencies on previous rounds.

2. **Independent re-derivation results** (site-specific payload model):
   - SE throughput: 537,000 t/yr ✅
   - Rocket throughput: 49,886 t/yr ✅
   - Throughput ratio: 10.8x ✅
   - Moderate ISRU: 30 Mt Earth, SE 58yr, Rocket 604yr ✅
   - SE cost: $7.2T ✅
   - Rocket cost (site-specific): $55.2T ✅
   - Water: 1,825,000 / 182,500 / 73,000 t/yr ✅
   - CO2 ratio: 162:1 ✅
   - SE imperfect ops: 58→66→82yr ✅

3. **Initial 9/12 direct-match** — 3 mismatches traced to my simplified 125t average payload assumption (vs paper's site-specific ~135.9t average). Using site-specific payloads: **ALL MATCH**.

4. **Fixed recommendation letter draft**: Updated all numbers from old values ($60T, 241yr, 176:1) to match paper ($55.2T, 603yr, 162:1). Added NPV reference.

## Verification Summary

| Check | Status |
|-------|--------|
| Independent script works standalone | ✅ |
| Core throughput numbers match | ✅ |
| All ISRU scenario earth masses match | ✅ |
| Timelines match (1yr ceil diff in rocket) | ✅ |
| Cost (site-specific) matches $55.23T | ✅ |
| Water model matches 73,000 t/yr | ✅ |
| CO₂ ratio matches 162:1 | ✅ |
| Hybrid Pareto shows 100% SE unique optimum | ✅ |
| Imperfect ops ranges match | ✅ |

## Next Round (30): ISRU Break-Even Analysis

Find the exact ISRU fraction where different strategies become viable:
- At what ISRU fraction does SE become faster than 100yr?
- At what ISRU fraction does rocket become "impractical" (>500yr)?
- Value of information: what's it worth to resolve ISRU uncertainty?
