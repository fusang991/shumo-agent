# C100 Long-Run Archive Manifest

## Overview

- **Problem**: 2025 CUMCM C题 — NIPT Timing and Fetal Abnormality Detection
- **Total rounds**: 152 (and counting)
- **Total scripts**: 45 Python scripts
- **Total verifiers**: 32 verification types
- **Paper**: 19 pages, LaTeX (cumcmthesis), compilable with xelatex
- **Figures**: 9 PNG figures
- **Trust assessment**: Overall ★★★★☆

## Directory Structure

```
c100_longrun/
├── outputs/
│   ├── c100_results.xlsx          # Final output spreadsheet
│   ├── scoreboard.json            # Machine-readable state tracker
│   ├── MODEL_SELECTION.md         # Model comparison records
│   ├── results_table.md           # Summary results table
│   ├── round_XXX_summary.md       # Per-round summaries (1-152)
│   ├── judge_round_XXX.md         # Judge reports every ~5 rounds
│   ├── score_round_XXX.json       # Per-round score snapshots
│   ├── segment_XXX_summary.md     # Segment-level summaries
│   ├── q{1,2,3,4}_*.json          # Per-question result files
│   ├── *_r{round}_*.json          # Round-specific verification outputs
│   ├── figures/                   # 9 PNG figures
│   └── batch_logs/                # Freeecode batch execution logs
├── scripts/c100_longrun/
│   ├── solve_q*.py                # 13 solver scripts
│   ├── *_verif*.py                # Verification scripts
│   └── *.py                       # Analysis and utility scripts
└── paper/c100_longrun/
    ├── main.tex                   # Paper entry point
    ├── sections/                  # 11 LaTeX section files
    ├── figures/                   # Paper figures (symlinked/copied)
    └── main.pdf                   # Compiled output
```

## Script Inventory

### Solvers (13)

| Script | Question | Method | Key Output |
|--------|----------|--------|-----------|
| `solve_q1_baseline.py` | Q1 | OLS baseline | `q1_baseline_comparison.json` |
| `solve_q1_enhanced.py` | Q1 | Mixed effects (A2) | `q1_enhanced_comparison.json` |
| `solve_q2_baseline.py` | Q2 | CART baseline | `q2_baseline_comparison.json` |
| `solve_q2_refined.py` | Q2 | CART refined | `q2_results.json` |
| `solve_q2_corrected_leftcensoring.py` | Q2 | LC-corrected CART | `q2_corrected_leftcensoring.json` |
| `solve_q3.py` | Q3 | Multi-factor baseline | `q3_results.json` |
| `solve_q3_refined.py` | Q3 | Multi-factor refined | `q3_refined_results.json` |
| `solve_q3_corrected_leftcensoring.py` | Q3 | LC-corrected | `q3_corrected_leftcensoring.json` |
| `solve_q3_risk_fixed.py` | Q3 | Threshold method | `q3_risk_fixed_results.json` |
| `solve_q3_cox_ph.py` | Q3 | Cox PH model | `q3_cox_ph_r52.json` |
| `solve_q4_baseline.py` | Q4 | Baseline methods | `q4_results.json` |
| `solve_q4_refined.py` | Q4 | Refined detection | `q4_refined_results.json` |
| `solve_q4_mahalanobis.py` | Q4 | Mahalanobis distance | `q4_mahalanobis_results.json` |

### Verification Scripts (9)

| Script | Checks | Key Output |
|--------|--------|-----------|
| `integration_verifier.py` | All outputs, sample sizes, ranges | stdout scoreboard |
| `test_full_reproduction.py` | Bit-exact solver reproducibility | `reproduction_report_r26.json` |
| `cross_model_consistency.py` | 23 cross-model consistency checks | `cross_model_consistency_r28.json` |
| `boundary_condition_test.py` | 19 boundary checks | `boundary_test_r27.json` |
| `data_perturbation_test.py` | 3-level noise perturbation | `data_perturbation_r51.json` |
| `paper_json_consistency.py` | 20 paper-vs-JSON numerical checks | `paper_json_consistency_r54.json` |
| `xlsx_json_consistency.py` | 3 xlsx-vs-JSON checks | `xlsx_json_consistency_r99.json` |
| `cox_ph_diagnostics.py` | Schoenfeld/Martingale/time-varying | `q3_cox_ph_diagnostics_r54.json` |
| `independent_verifier.py` | Independent result verification | `independent_verification_r3.json` |

### Analysis Scripts (13)

| Script | Purpose | Key Output |
|--------|---------|-----------|
| `sensitivity_analysis_q2.py` | CART split bootstrap sensitivity | `sensitivity_analysis_q2.json` |
| `seed_sensitivity_analysis.py` | Cross-seed stability (5 seeds) | `seed_sensitivity_r46.json` |
| `risk_function_sensitivity.py` | 9-scenario risk function comparison | `risk_function_sensitivity_r29.json` |
| `q4_type_specific_analysis.py` | Per-abnormality-type analysis | `q4_type_specific_analysis.json` |
| `q4_combined_threshold_search.py` | 392-combination threshold search | `q4_combined_threshold_search.json` |
| `q4_anomaly_comparison.py` | 6 methods × 3 feature sets | `q4_anomaly_comparison_r74.json` |
| `q4_smote_exploration.py` | SMOTE oversampling exploration | `q4_smote_exploration_r82.json` |
| `q4_ee_bootstrap.py` | EE bootstrap (B=1000) | `q4_ee_bootstrap_r87.json` |
| `q4_l1o_sensitivity.py` | Leave-one-out sensitivity (12 iters) | `q4_l1o_sensitivity_r84.json` |
| `q4_label_analysis.py` | Label definition sensitivity | `q4_label_analysis_r101.json` |
| `q1_lopo_cv_diagnosis.py` | LOPO-CV for mixed model | `q1_lopo_cv_diagnosis_r71.json` |
| `q1_variance_decomposition.py` | FE/RE variance decomposition | `q1_variance_decomposition_r72.json` |
| `q1_re_covariate_expansion.py` | RE covariate expansion test | `q1_re_covariate_expansion_r83.json` |

### Utility Scripts (5)

| Script | Purpose |
|--------|---------|
| `generate_figures.py` | Generate all 9 paper figures |
| `generate_figures_r78.py` | Updated figure generation |
| `generate_xlsx_output.py` | Generate c100_results.xlsx |
| `data_profile.py` | Data profiling and summary stats |
| `data_quality_check.py` | Data quality checks |

### Other Scripts (5)

| Script | Purpose |
|--------|---------|
| `left_censoring_depth.py` | LC depth analysis |
| `left_censoring_partial_id.py` | LC partial identification bounds |
| `q1_early_trajectory_validation.py` | Early trajectory validation |
| `q1_q4_unified_cv.py` | Unified CV framework |
| `check_label_refs.py` | Cross-reference label checks |

## Verification Summary

| Type | Count | Last Pass |
|------|-------|-----------|
| Integrated verifier | 27 checks | R151 |
| Full reproduction | 9 solvers bit-exact | R151 |
| Paper-JSON consistency | 20 checks | R151 |
| xlsx-JSON consistency | 3 checks | R151 |
| Cross-model consistency | 23 checks | R152 |
| Boundary conditions | 19 checks | R152 |
| Total verification types | 32 | R152 |

## Key Results

| Question | Final Model | Key Metric |
|----------|------------|-----------|
| Q1 | Mixed effects (random intercept+slope) | cond R²=0.89, LOPO-CV R²=0.03 |
| Q2 | CART (3 groups) + interval estimation | Log-Rank χ²=22.8, p=1.1e-5 |
| Q3 | Stratified survival + Cox PH | All multi-factor R²<0 |
| Q4 | Xconc < -0.024 threshold | Sens=52.9%, Spec=89.2%, F1=0.450 |

## File Size Summary

| Type | Count | Size Range |
|------|-------|-----------|
| Python scripts | 45 | 4-26 KB |
| JSON results | 62 | 0.5-144 KB |
| Round summaries | 101 | 0.2-4 KB |
| Judge reports | 20 | 1.4-11 KB |
| Score snapshots | 16 | 0.5-3 KB |
| Figures | 9 | PNG |
| Paper PDF | 1 | 1.1 MB |
