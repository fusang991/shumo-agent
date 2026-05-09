# Round 26 Summary — Environmental Lifecycle Assessment

## Overview
Extended the environmental analysis beyond transport operations to include manufacturing and propellant production lifecycle phases.

## Key Actions

### 1. Environmental LCA Script
- Created `round026_environmental_lca.py`
- Modeled manufacturing emissions, propellant production, and operations for both SE and rockets

### 2. Key Findings

| Phase | SE (Mt CO₂) | Rocket (Mt CO₂) |
|-------|:-----------:|:----------------:|
| Manufacturing | 3.17 | 112.40 |
| Propellant production | 0 | 380.01 |
| Operations | 1.50 | 243.00 |
| **Total (grid)** | **4.67** | **735.41** |
| **Total (renewable)** | **3.23** | **735.41** |
| **SE:Rocket ratio** | | **1:157 (grid) / 1:228 (renewable)** |

**Surprising finding**: SE manufacturing (primarily harbour steel/concrete) dominates SE lifecycle emissions at 68%. For rockets, propellant production dominates at 52%.

**Bottom line**: The lifecycle ratio (1:157-228) is of the same order as the operations-only ratio (1:162). Manufacturing phase does not change the environmental ranking.

### 3. Paper Updated
- Added Section 7 subsection "Full Lifecycle Assessment"
- Includes lifecycle comparison table
- Paper recompiled to 23 pages (within 25-page limit)

## Next: R27-29
- Final verification scoreboard update
- Segment summary
- Handoff documentation
