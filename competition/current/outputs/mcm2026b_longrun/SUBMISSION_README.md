# MCM 2026 Problem B — Moon Colony Transport Model

## Team Information
- **Problem**: 2026 MCM Problem B: Creating a Moon Colony Using a Space Elevator System
- **Team**: #2407891
- **Solution**: Moon Colony Transport Optimization: Comparing Space Elevator, Rocket, and Hybrid Strategies

## Deliverables

| File | Description |
|:-----|:------------|
| `main.pdf` | Final solution paper (25 content pages + 1 AI Use Report) |
| `main.tex` | LaTeX source (includes all 9 sections via `\input`) |
| `sections/` | 9 section TeX files + AI use report |
| `figures/` | 6 vector PDF figures (Pareto, TOPSIS radar, timeline bars, CO2 bars, ISRU breakeven, reliability) |
| `scripts/` | All modeling and verification scripts (Python) |
| `scoreboard.json` | Cumulative experiment tracking (81+ rounds) |

## How to Reproduce

### Prerequisites
- Python 3.8+ with standard library
- LaTeX distribution (pdfLaTeX)
- 500 MB free disk space for build artifacts

### Steps

1. **Run core models** (creates output JSON files):
   ```bash
   cd scripts/mcm2026b_longrun
   python round001_baseline_model.py
   python round002_isru_and_sensitivity.py
   python round003_hybrid_optimization.py
   python round004_npv_and_sites.py
   python round006_imperfect_water_environment.py
   python round011_launch_site_optimization.py
   ```

2. **Run verification**:
   ```bash
   python round029_independent_re_derivation.py
   python round052_paper_json_consistency.py
   ```

3. **Build paper**:
   ```bash
   cd paper/mcm2026b_longrun
   pdflatex main.tex
   pdflatex main.tex  # second pass for TOC
   ```

### Quick Verification
The independent re-derivation script (`round029_independent_re_derivation.py`)
computes ALL key results from first principles without importing any
existing code. If it passes 12/12 checks, the model is correctly implemented.

```bash
python round029_independent_re_derivation.py
# Expected output: "ALL CHECKS PASSED — Paper claims independently verified"
```

## Key Results

| Metric | Space Elevator + ISRU | Rocket Only | Ratio |
|--------|:--------------------:|:-----------:|:----:|
| Total cost | $7.20T | $55.18T | 1:7.7 |
| Construction timeline | 58 yr | 604 yr | 1:10.4 |
| CO₂ emissions | 1.5 Mt | 243 Mt | 1:162 |
| Launches | 0 | 220,751 | — |
| Water (annual Earth-sourced) | 73,000 t | 73,000 t | — |

## Recommendation
Adopt the Space Elevator System with Moderate ISRU (70%) as the primary
transport infrastructure. Use rockets only for initial deployment and
emergency backup.

## File Organization
```
mcm2026b_longrun/
├── paper/
│   └── mcm2026b_longrun/
│       ├── main.pdf          # Final paper
│       ├── main.tex          # LaTeX master
│       ├── sections/         # 9 section files
│       ├── figures/          # 6 PDF figures
│       └── ai_use_report.tex # AI use report
├── scripts/
│   └── mcm2026b_longrun/     # 30+ Python scripts
├── outputs/
│   └── mcm2026b_longrun/     # JSON results, summaries, judge reports
├── MODEL_SELECTION.md        # Model selection record
└── PAPER_STORYLINE.md        # Paper narrative
```
