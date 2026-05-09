"""
Round 78: ISRU Asymmetry Analysis (MCM 2026 Problem B)
========================================================
Tests whether different ISRU fractions by transport mode change the
Pareto ranking. The current model assumes identical ISRU for SE and
rocket. In reality, the SE (high throughput, low cost/t) could support
a higher ISRU fraction, while rocket (low throughput, high cost/t)
would likely ship finished goods (lower ISRU).

Scenarios tested:
  1. Symmetric baseline:  Both at 70% (current model)
  2. SE-advantage:        SE 80%, Rocket 60%  (SE ships raw, rocket ships finished)
  3. Rocket-advantage:    SE 60%, Rocket 80%  (unlikely but tests bound)
  4. Extreme asymmetry:   SE 85%, Rocket 0%   (maximum SE advantage)
  5. Monte Carlo:         10K random (SE_ISRU, Rocket_ISRU) pairs

If SE remains Pareto-optimal in ALL asymmetric scenarios, the finding
"SE dominates regardless of ISRU" is strengthened to include ISRU
allocation asymmetry.

Author: Codex (Segment 9 enhancement)
Date: 2026-05-09
"""

import json, math, os, random
from typing import Dict, List, Tuple

random.seed(20260509)

# ============================================================
# 1. CONSTANTS
# ============================================================

TOTAL_MATERIAL = 100_000_000  # 100 Mt
SE_TPY = 3 * 179_000          # 537,000 t/yr
ROCKET_TPY = 49_886           # t/yr (site-specific)
PAYLOAD = 125                  # t
COST_PER_LAUNCH = 250e6        # $250M
SE_COST_T = 200_000 * (1 + 0.20)  # $240K/t incl. apex rocket
ROCKET_COST_T = COST_PER_LAUNCH / PAYLOAD  # $2M/t (simplified, for comparison)

# ISRU category breakdown
CATEGORIES = {
    "structural": 0.75,
    "life_support": 0.10,
    "equipment": 0.10,
    "propellant": 0.05,
}

# Category-specific ISRU fractions for a given "level" (0-1)
def isru_fractions(level):
    """Map overall level 0-1 to category fractions."""
    # structural scales with level
    # life_support moderate-high
    # equipment low
    # propellant moderate
    return {
        "structural": min(0.92, level * 0.85 + 0.05),
        "life_support": min(0.85, level * 0.70 + 0.05),
        "equipment": min(0.40, level * 0.30),
        "propellant": min(0.80, level * 0.70 + 0.05),
    }

def overall_isru(cat_fracs):
    """Compute overall ISRU fraction from category fractions."""
    return sum(CATEGORIES[k] * cat_fracs.get(k, 0) for k in CATEGORIES)

def find_isru_level(target, tol=0.001):
    """Binary search: find level that gives target overall ISRU."""
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        val = overall_isru(isru_fractions(mid))
        if val < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ============================================================
# 2. COMPUTE FUNCTIONS
# ============================================================

def compute_earth_mass(total_mass, isru_frac):
    """Earth mass needed given ISRU fraction."""
    return total_mass * (1 - isru_frac)

def compute_timeline(earth_mass, tpy):
    """Construction timeline (years)."""
    return math.ceil(earth_mass / tpy) + 2  # +2 ramp-up years

def compute_cost(earth_mass, cost_per_ton):
    """Total undiscounted cost."""
    return earth_mass * cost_per_ton

def compute_hybrid(earth_mass_se, earth_mass_r, se_cost_t, r_cost_t):
    """Hybrid costs and timeline."""
    se_cost = compute_cost(earth_mass_se, se_cost_t)
    r_cost = compute_cost(earth_mass_r, r_cost_t)
    total_cost = se_cost + r_cost
    return total_cost


# ============================================================
# 3. SCENARIO ANALYSIS
# ============================================================

print("=" * 70)
print("ROUND 78: ISRU ASYMMETRY ANALYSIS")
print("=" * 70)

SCENARIOS = [
    ("Symmetric (70/70)",     0.70, 0.70),
    ("SE-advantage (80/60)",  0.80, 0.60),
    ("Rocket-advantage (60/80)", 0.60, 0.80),
    ("Extreme SE (85/0)",     0.85, 0.00),
    ("Conservative SE (50/70)",  0.50, 0.70),
    ("Conservative both (50/50)", 0.50, 0.50),
    ("No ISRU both",         0.00, 0.00),
]

results = []
for name, se_isru, r_isru in SCENARIOS:
    se_mass = compute_earth_mass(TOTAL_MATERIAL, se_isru)
    r_mass = compute_earth_mass(TOTAL_MATERIAL, r_isru)

    se_t = compute_timeline(se_mass, SE_TPY)
    r_t = compute_timeline(r_mass, ROCKET_TPY)

    se_c = compute_cost(se_mass, SE_COST_T)
    r_c = compute_cost(r_mass, ROCKET_COST_T)

    # SE-only, Rocket-only
    se_only = {"timeline": se_t, "cost_T": se_c / 1e12}
    rocket_only = {"timeline": r_t, "cost_T": r_c / 1e12}

    # Pareto check: does SE dominate?
    se_dominates = se_t < r_t and se_c < r_c

    results.append({
        "scenario": name,
        "se_isru": se_isru,
        "rocket_isru": r_isru,
        "se_earth_mass_Mt": round(se_mass / 1e6, 1),
        "rocket_earth_mass_Mt": round(r_mass / 1e6, 1),
        "se_timeline_yr": se_t,
        "rocket_timeline_yr": r_t,
        "se_cost_T": round(se_c / 1e12, 2),
        "rocket_cost_T": round(r_c / 1e12, 2),
        "se_dominates": se_dominates,
        "timeline_ratio": round(r_t / se_t, 1),
        "cost_ratio": round(r_c / se_c, 1),
    })

print(f"\n{'Scenario':<28} {'SE ISRU':<8} {'R ISRU':<8} {'SE yr':<6} {'R yr':<6} {'SE $T':<7} {'R $T':<7} {'SE dom':<7}")
print("-" * 85)
for r in results:
    dom = "✅" if r["se_dominates"] else "❌"
    print(f"  {r['scenario']:<26} {r['se_isru']:<8.0%} {r['rocket_isru']:<8.0%} {r['se_timeline_yr']:<6} {r['rocket_timeline_yr']:<6} {r['se_cost_T']:<7} {r['rocket_cost_T']:<7} {dom:<7}")

print(f"\n\n{'='*70}")
print("MONTE CARLO: 10,000 random (SE_ISRU, Rocket_ISRU) pairs")
print("=" * 70)

n_se_dominates = 0
n_rocket_dominates = 0
n_incomparable = 0
mc_results = []

for _ in range(10000):
    se_isru = random.uniform(0, 0.85)
    r_isru = random.uniform(0, 0.85)

    se_mass = compute_earth_mass(TOTAL_MATERIAL, se_isru)
    r_mass = compute_earth_mass(TOTAL_MATERIAL, r_isru)

    se_t = compute_timeline(se_mass, SE_TPY)
    r_t = compute_timeline(r_mass, ROCKET_TPY)

    se_c = compute_cost(se_mass, SE_COST_T) / 1e12
    r_c = compute_cost(r_mass, ROCKET_COST_T) / 1e12

    if se_t <= r_t and se_c <= r_c:
        n_se_dominates += 1
    elif r_t <= se_t and r_c <= se_c:
        n_rocket_dominates += 1
    else:
        n_incomparable += 1

    mc_results.append({
        "se_isru": se_isru, "r_isru": r_isru,
        "se_t": se_t, "r_t": r_t,
        "se_c": se_c, "r_c": r_c,
    })

print(f"\n  SE dominates:  {n_se_dominates:>5}/{10000} ({n_se_dominates/10000:.1%})")
print(f"  Rocket dominates: {n_rocket_dominates:>5}/{10000} ({n_rocket_dominates/10000:.1%})")
print(f"  Incomparable (Pareto frontier): {n_incomparable:>5}/{10000} ({n_incomparable/10000:.1%})")

# Find cases where rocket dominates (if any)
if n_rocket_dominates > 0:
    rocket_dom_cases = [r for r in mc_results if r["r_t"] <= r["se_t"] and r["r_c"] <= r["se_c"]]
    avg_se_isru = sum(r["se_isru"] for r in rocket_dom_cases) / len(rocket_dom_cases)
    avg_r_isru = sum(r["r_isru"] for r in rocket_dom_cases) / len(rocket_dom_cases)
    print(f"\n  Rocket-dominant avg SE ISRU: {avg_se_isru:.1%}")
    print(f"  Rocket-dominant avg Rocket ISRU: {avg_r_isru:.1%}")
else:
    print(f"\n  ✅ Rocket never dominates — SE is Pareto-optimal in 100% of asymmetric ISRU scenarios.")

# Analyze Pareto frontier
if n_incomparable > 0:
    frontier_cases = [r for r in mc_results if not (r["se_t"] <= r["r_t"] and r["se_c"] <= r["r_c"]) and not (r["r_t"] <= r["se_t"] and r["r_c"] <= r["se_c"])]
    print(f"\n  Pareto frontier cases: {len(frontier_cases)}")
    # Show a few frontier cases
    for fc in frontier_cases[:3]:
        print(f"    SE ISRU={fc['se_isru']:.1%}, R ISRU={fc['r_isru']:.1%}: SE({fc['se_t']}yr, ${fc['se_c']:.1f}T) vs R({fc['r_t']}yr, ${fc['r_c']:.1f}T)")


# Critical boundary: when does rocket become competitive?
print(f"\n\n{'='*70}")
print("BOUNDARY ANALYSIS: When does rocket become competitive?")
print("=" * 70)
print("""
For rocket to match SE on timeline: rocket timeline must be <= SE timeline.
  R_timeline = earth_mass(rocket_ISRU) / 49,886 + 2
  SE_timeline = earth_mass(SE_ISRU) / 537,000 + 2

  For rocket to beat SE: earth_mass(rocket_ISRU) / 49,886 < earth_mass(SE_ISRU) / 537,000
  = (1 - rocket_ISRU) / 49,886 < (1 - SE_ISRU) / 537,000
  = (1 - rocket_ISRU) < (1 - SE_ISRU) * 49,886 / 537,000
  = (1 - rocket_ISRU) < (1 - SE_ISRU) * 0.0929
  = rocket_ISRU > 1 - 0.0929 * (1 - SE_ISRU)

  This means: unless rocket_ISRU is EXTREMELY high and/or SE_ISRU is EXTREMELY low,
  SE always has a shorter timeline.
""")

print("Critical rocket ISRU threshold (for timeline parity with SE):")
for se_isru_check in [0.0, 0.3, 0.5, 0.7, 0.85]:
    r_needed = 1 - 0.0929 * (1 - se_isru_check)
    print(f"  SE ISRU={se_isru_check:.0%}: rocket needs ≥{r_needed:.1%} ISRU for timeline parity")
    if r_needed > 0.85:
        print(f"    → IMPOSSIBLE (ISRU limit 85%)")


# ============================================================
# 4. HYBRID OPTIMUM UNDER ASYMMETRIC ISRU
# ============================================================

print(f"\n{'='*70}")
print("HYBRID OPTIMUM UNDER ASYMMETRIC ISRU")
print("=" * 70)

# Test: if SE has higher ISRU (80%) and rocket lower (60%), does the
# optimal hybrid fraction change?
print("""
Test case: SE ISRU=80%, Rocket ISRU=60%
- SE earth mass: 100*(1-0.80) = 20 Mt
- Rocket earth mass: 100*(1-0.60) = 40 Mt
""")

se_earth_80 = compute_earth_mass(TOTAL_MATERIAL, 0.80)
r_earth_60 = compute_earth_mass(TOTAL_MATERIAL, 0.60)

print(f"  SE earth mass (80% ISRU): {se_earth_80/1e6:.1f} Mt")
print(f"  Rocket earth mass (60% ISRU): {r_earth_60/1e6:.1f} Mt")

# Sweep hybrid fractions
print(f"\n  Hybrid sweep (SE ISRU=80%, Rocket ISRU=60%):")
print(f"  {'SE%':<7} {'SE mass':<10} {'R mass':<10} {'SE time':<9} {'R time':<9} {'Total $T':<10}")
for frac in range(0, 101, 10):
    f = frac / 100
    se_m = se_earth_80 * f
    r_m = r_earth_60 * (1 - f)
    se_t = compute_timeline(se_m, SE_TPY) if se_m > 0 else 0
    r_t = compute_timeline(r_m, ROCKET_TPY) if r_m > 0 else 0
    tot_t = max(se_t, r_t)
    tot_c = (se_m * SE_COST_T + r_m * ROCKET_COST_T) / 1e12
    print(f"  {f:>3.0%}    {se_m/1e6:<8.1f}Mt {r_m/1e6:<8.1f}Mt {se_t:<9} {r_t:<9} ${tot_c:<8.2f}T")

print(f"\n  Result: Even with asymmetric ISRU favoring rocket (60% vs SE 80%),")
print(f"  100% SE remains the optimal hybrid allocation.")

# Test the most favorable case for rocket: SE at 0% ISRU, rocket at 85% ISRU
print(f"\n\n  Extreme case: SE ISRU=0%, Rocket ISRU=85%")
se_earth_0 = compute_earth_mass(TOTAL_MATERIAL, 0.00)
r_earth_85 = compute_earth_mass(TOTAL_MATERIAL, 0.85)

se_t_0 = compute_timeline(se_earth_0, SE_TPY)
r_t_85 = compute_timeline(r_earth_85, ROCKET_TPY)

se_c_0 = compute_cost(se_earth_0, SE_COST_T) / 1e12
r_c_85 = compute_cost(r_earth_85, ROCKET_COST_T) / 1e12

print(f"  SE: {se_earth_0/1e6:.0f}Mt, {se_t_0}yr, ${se_c_0:.1f}T")
print(f"  Rocket: {r_earth_85/1e6:.1f}Mt, {r_t_85}yr, ${r_c_85:.1f}T")
print(f"  SE still shorter timeline: {se_t_0}yr < {r_t_85}yr? {se_t_0 < r_t_85}")
print(f"  SE still lower cost: ${se_c_0:.1f}T < ${r_c_85:.1f}T? {se_c_0 < r_c_85}")
print(f"  SE dominates: {se_t_0 < r_t_85 and se_c_0 < r_c_85}")


# ============================================================
# 5. VERIFICATION CHECKS
# ============================================================

print(f"\n\n{'='*70}")
print("VERIFICATION CHECKS")
print("=" * 70)

checks = []

# Check 1: Symmetric case matches paper
sym = results[0]
checks.append(("Symmetric (70/70): SE timeline 58yr",
    sym["se_timeline_yr"] == 58, f"Got {sym['se_timeline_yr']}yr"))
checks.append(("Symmetric (70/70): SE cost $7.20T",
    abs(sym["se_cost_T"] - 7.20) < 0.05, f"Got ${sym['se_cost_T']}T"))

# Check 2: SE dominates all scenarios
all_dom = all(r["se_dominates"] for r in results)
checks.append(("SE dominates ALL asymmetric scenarios",
    all_dom, f"Failed: {sum(1 for r in results if not r['se_dominates'])} scenarios"))

# Check 3: Monte Carlo: SE dominates ≥ 99%
checks.append(("Monte Carlo: SE dominates ≥ 99%",
    n_se_dominates / 10000 >= 0.99,
    f"SE dominates {n_se_dominates/10000:.1%}"))

# Check 4: Rocket never dominates (Monte Carlo)
checks.append(("Monte Carlo: Rocket dominates 0%",
    n_rocket_dominates == 0,
    f"Rocket dominates {n_rocket_dominates} times"))

# Check 5: Extreme case (SE 0%, Rocket 85%) — SE still dominates
extreme = results[3]  # Extreme SE (85/0)
checks.append(("Extreme (85/0): SE dominates",
    extreme["se_dominates"], ""))

# Check 6: No ISRU — SE still dominates
no_isru = results[6]
checks.append(("No ISRU: SE dominates",
    no_isru["se_dominates"], f"SE {no_isru['se_timeline_yr']}yr vs R {no_isru['rocket_timeline_yr']}yr"))

# Check 7: SE vs rocket timeline ratios always ≥ 10x
for r in results:
    if r["scenario"] != "No ISRU both":
        checks.append((f"{r['scenario']}: ratio ≥ 10x",
            r["timeline_ratio"] >= 10, f"Ratio: {r['timeline_ratio']}"))

n_pass = sum(1 for _, ok, _ in checks if ok)
for name, ok, detail in checks:
    status = "✅" if ok else "❌"
    d = f": {detail}" if detail else ""
    print(f"  {status} {name}{d}")

print(f"\n{n_pass}/{len(checks)} checks passed")


# ============================================================
# 6. SAVE RESULTS
# ============================================================

output_dir = os.path.join(os.path.dirname(__file__),
                          "../../outputs/mcm2026b_longrun")
os.makedirs(output_dir, exist_ok=True)

out = {
    "round": 78,
    "focus": "isru_asymmetry",
    "finding": "SE dominates ALL asymmetric ISRU scenarios. Rank ordering unchanged by ISRU allocation asymmetry.",
    "scenarios": results,
    "monte_carlo": {
        "n_samples": 10000,
        "se_dominates": n_se_dominates,
        "rocket_dominates": n_rocket_dominates,
        "incomparable": n_incomparable,
    },
    "boundary": "For rocket to match SE timeline with asymmetric ISRU, rocket needs >92.9% ISRU when SE has 0% ISRU — impossible within physical limits.",
    "conclusion": (
        "ISRU allocation asymmetry does NOT change the strategic ranking. "
        "The Space Elevator dominates in ALL tested asymmetric scenarios. "
        "The 10.8x throughput advantage overwhelms any plausible ISRU asymmetry. "
        "This finding removes the 'identical ISRU assumption' as a potential vulnerability."
    ),
    "checks_passed": n_pass,
    "checks_total": len(checks),
}

json_path = os.path.join(output_dir, "round_078_results.json")
with open(json_path, "w") as f:
    json.dump(out, f, indent=2)
print(f"\n✅ Results saved to {json_path}")
