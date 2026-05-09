# Segment 9 Plan — MCM 2026 Problem B (Rounds 76-85)

> **Entry state**: Round 75, submission-ready. 521/521 checks passing.
> Paper: 25 content pages + 1 AI report, compiles 0 warnings.
> All models frozen. Overall champion: Space Elevator + Moderate ISRU.
> **Mode**: Enhancement + packaging (not re-modeling).

## Start Conditions
- scoreboard.round = 75 (must start at 76)
- Project is submission-ready by all metrics
- 5 problem tasks all complete
- 3 adversarial judge checkpoints: all CONTINUE
- Adversarial judge R72 advisory: check NPV methodology documentation

## Round-by-Round Plan

| Round | Focus | Expected Deliverable |
|:-----:|-------|---------------------|
| **76** | Baseline check + segment plan | Verification pass, plan doc, MODEL_SELECTION.md update |
| **77** | NPV methodology doc | Script checking annual spend profile, methodology note |
| **78** | ISRU asymmetry analysis | Script + results showing different ISRU by transport mode |
| **79** | Environmental metric expansion | Quantified O₃, noise, debris, land use impacts |
| **80** | Manufacturing constraints + gate | Analysis of 367 rockets/yr feasibility + score/judge R80 |
| **81** | Paper integration | Integrate all enhancements within 25-page budget |
| **82** | Submission packaging | ZIP archive of code + paper + README |
| **83** | Final adversarial judge | Final CONTINUE/REVISE/BLOCK verdict |
| **84** | Final paper polish | Fix any judge-identified issues |
| **85** | Segment completion | Scoreboard, summary, handoff to Segment 10 |

## Adversarial Judge Gates
- **R80**: Stage gate (5-round check). Must generate `judge_round_080.md` + `score_round_080.json`
- **R85**: Segment-end gate. Must generate `judge_round_085.md` + `score_round_085.json`

## Paper 25-Page Budget Strategy
Paper is at 25 content pages. Enhancements must be minimal:
- NPV note: 2-3 sentences in Section 5
- ISRU asymmetry: 3-4 sentences in Section 4
- Environmental metrics: extend existing table in Section 7
- Manufacturing constraints: 2-3 sentences in Limitations (Section 8)
- Total additions: ~10-15 sentences → compensate with tightening elsewhere

## Risk Register
| Risk | Impact | Mitigation |
|------|--------|------------|
| Paper exceeds 25 pages | High | Tighten prose, reduce redundancy |
| Enhancements show nothing new | Low | Report null result — still valuable |
| Scripts break with new Python/env | Medium | Test before claiming success |
| Submission package too large | Low | Exclude __pycache__, .log, .aux |

## Success Criteria
1. All 4 advisory items addressed (NPV, ISRU asymmetry, env metrics, mfg constraints)
2. Submission package created
3. Scoreboard updated through R85
4. Judge reports at R80 and R85: both CONTINUE
5. Paper remains ≤25 content pages, compiles with 0 warnings
6. Verification checks maintained at ≥521/521
