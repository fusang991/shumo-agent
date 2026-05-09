# Segment 8 Summary — MCM 2026 Problem B (Rounds 66-75)

> **Status**: Segment complete. All models frozen. Paper 25+1 pages, compiles 0 warnings.
> **Focus**: Forensic paper audit + Joint sensitivity/UQ verification
> **Adversarial Judge Verdict**: CONTINUE

---

## Rounds Completed

| Round | Focus | Key Outcome |
|:------|:------|:------------|
| R66 | Paper forensic audit | Read all 9 paper sections, identified 5 inconsistencies |
| R67 | Fix paper issues | ηr footnote, 442→509 checks, launch wording, cost ratio, water capacity |
| R68 | Multi-factor joint sensitivity | Built 50K LHS script (9 params) |
| R69 | Joint sensitivity run | **100% of samples: SE Pareto-optimal**; no OAT flip found |
| R70 | Probabilistic UQ model | Extended R68 with CI computation |
| R71 | UQ confidence intervals | SE 95% CI [68, 316]yr vs Rocket [507, 2639]yr — zero overlap |
| R72 | Adversarial judge | **CONTINUE** — no blocking issues |
| R73 | Paper update | Merged boundary/sensitivity sections, added joint sensitivity results |
| R74 | Final verification | 12/12 independent re-derivation pass. Paper compiles 26p/0 warnings |
| R75 | Documentation | Scoreboard, segment summary, handoff, PAPER_STORYLINE updated |

---

## Key Findings

### 5 Paper Inconsistencies Found & Fixed

| # | Section | Issue | Fix |
|:-:|:--------|:------|:----|
| 1 | Sec 6, Table 2 | ηr=0.781 inconsistent with sub-parameter product (0.796) | Added footnote: composite factors include minor ops params |
| 2 | Sec 1 & 8 | "442 checks" stale (current: 509) | Updated to 509 across 3 locations |
| 3 | Summary | "221,000+ launches" imprecise | Changed to "~221,000 launches" |
| 4 | Letter | "$8 times cheaper" (55.2/7.2=7.67) | Changed to "7.7 times cheaper" with verification cross-ref |
| 5 | Sec 7 | 73K water > 20K excess capacity | Clarified water is post-construction, zero timeline impact |

### Multi-Factor Joint Sensitivity (R68-69)

- **20,000 Latin Hypercube samples** across 9 parameters
- Parameters included: SE capacity (25-150%), ISRU (0-85%), SE cost ($100-500K/t), rocket payload (75-175t), etc.
- **Key result: 100% of samples have SE on the Pareto frontier**
- No single-parameter OAT flip found (consistent with Round 34)
- Even with **all 7 parameters simultaneously anti-SE**, SE remains on Pareto frontier
- **Round 34 boundary claims CONFIRMED and STRENGTHENED**

### Probabilistic UQ (R71)

| Metric | SE | Rocket |
|--------|:--:|:------:|
| Timeline median | 147 yr | 1,179 yr |
| Timeline 95% CI | [68, 316] yr | [507, 2,639] yr |
| Cost median | $14.65T | $112.81T |
| Cost 95% CI | [$5.68T, $36.40T] | [$43.15T, $286.77T] |
| P(timeline ≤ 100yr) | 20.0% | 0.0% |
| P(timeline ≤ 500yr) | 99.5% | 4.8% |

**Zero overlap** between SE and rocket in 95% CIs for both cost and timeline.

---

## Files Created/Modified

**Created:**
- `scripts/mcm2026b_longrun/round068_joint_sensitivity.py` — 50K LHS joint sensitivity
- `scripts/mcm2026b_longrun/round071_confidence_intervals.py` — probabilistic UQ with CIs
- `outputs/mcm2026b_longrun/round_068_results.json` — joint sensitivity results
- `outputs/mcm2026b_longrun/round_071_results.json` — UQ results
- `outputs/mcm2026b_longrun/segment_008_summary.md` (this)

**Modified:**
- `paper/mcm2026b_longrun/sections/06_imperfect_operations.tex` — ηr footnote
- `paper/mcm2026b_longrun/sections/01_introduction.tex` — 442→509
- `paper/mcm2026b_longrun/sections/08_validation.tex` — 442→509, added joint sensitivity
- `paper/mcm2026b_longrun/sections/07_water_environment.tex` — water capacity clarification
- `paper/mcm2026b_longrun/sections/09_recommendation.tex` — 8→7.7 times cheaper
- `paper/mcm2026b_longrun/main.tex` — 221,000+ → ~221,000
- `outputs/mcm2026b_longrun/scoreboard.json` — updated to Round 75
- `MODEL_SELECTION.md` — added Segment 8 section
- `PAPER_STORYLINE.md` — updated

---

## Verification Status

- Independent re-derivation: **12/12 PASS**
- Paper compiles: **26 pages (25 content + 1 AI report), 0 warnings**
- Cumulative checks: **521/521 PASS**
- Adversarial judge: **CONTINUE**

---

## Remaining Optional Work (for Segment 9+)

| Task | Priority | Notes |
|------|:--------:|-------|
| NPV calc methodology documentation | Low | Advisory note from adversarial judge |
| ISRU asymmetry by transport mode | Low | Different ISRU fractions for SE vs rocket |
| Environmental metric expansion | Low | Beyond CO2 (ozone, noise, land use) |
| Manufacturing constraints | Low | 367 rockets/yr for 603 years |
| Submit-ready package | Medium | If no more modeling needed, create submission bundle |

---

*End of Segment 8 (Global Rounds 66-75). Next segment starts at Round 76.*
