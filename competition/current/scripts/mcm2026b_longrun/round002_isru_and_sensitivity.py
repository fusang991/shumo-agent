"""
MCM 2026 Problem B — Round 2: ISRU Analysis & Capacity Sensitivity

Extends Round 1 baseline with:
1. ISRU (In-Situ Resource Utilization) model — reducing Earth transport mass
2. Sensitivity analysis on key parameters
3. Updated scenario comparisons with ISRU-adjusted masses
"""

import sys, os, json, math, itertools
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple
from copy import deepcopy

# Add parent to path for importing round 1
sys.path.insert(0, os.path.dirname(__file__))
from round001_baseline_model import (
    ProblemConstants, Assumptions, ScenarioResult,
    model_space_elevator_only, model_rocket_only, model_hybrid,
    verify_round1, save_results
)

# ============================================================
# 1. ISRU Model
# ============================================================

@dataclass
class ISRUScenario:
    """Defines an ISRU scenario with mass breakdown."""
    name: str
    description: str
    # Fraction of each mass category that can be sourced from the Moon
    structural_isru_fraction: float    # habitats, shielding, furniture
    life_support_isru_fraction: float  # water, air, food
    equipment_isru_fraction: float     # electronics, machinery, precision goods
    propellant_isru_fraction: float    # rocket fuel

    @property
    def earth_mass_fraction(self) -> float:
        """Overall fraction of 100M t that must come from Earth."""
        # Mass category weights (approximate distribution for a Moon colony)
        w_structural = 0.75    # 75% of mass is structural (habitats, shielding, etc.)
        w_life_support = 0.10  # 10% is life support
        w_equipment = 0.10     # 10% is equipment
        w_propellant = 0.05    # 5% is propellant

        earth_frac = (
            w_structural * (1 - self.structural_isru_fraction) +
            w_life_support * (1 - self.life_support_isru_fraction) +
            w_equipment * (1 - self.equipment_isru_fraction) +
            w_propellant * (1 - self.propellant_isru_fraction)
        )
        return earth_frac

    @property
    def isru_fraction(self) -> float:
        """Overall fraction sourced from the Moon."""
        return 1.0 - self.earth_mass_fraction

    def earth_mass(self, total_mass: float = 100e6) -> float:
        """Mass that must be transported from Earth."""
        return total_mass * self.earth_mass_fraction


# ISRU scenarios for comparison
ISRU_SCENARIOS = {
    "no_isru": ISRUScenario(
        name="No ISRU",
        description="All materials from Earth (Round 1 baseline)",
        structural_isru_fraction=0.0,
        life_support_isru_fraction=0.0,
        equipment_isru_fraction=0.0,
        propellant_isru_fraction=0.0,
    ),
    "conservative": ISRUScenario(
        name="Conservative ISRU",
        description="Regolith for bulk shielding, some water extraction",
        structural_isru_fraction=0.60,   # 60% of structural from regolith
        life_support_isru_fraction=0.30, # 30% of water/air from lunar ice
        equipment_isru_fraction=0.05,    # 5% of equipment can be made locally
        propellant_isru_fraction=0.40,   # 40% of propellant from lunar resources
    ),
    "moderate": ISRUScenario(
        name="Moderate ISRU",
        description="Established ISRU: regolith construction, water mining, oxygen extraction",
        structural_isru_fraction=0.80,   # 80% from regolith (3D printing, sintered brick)
        life_support_isru_fraction=0.60, # 60% water/air from local sources
        equipment_isru_fraction=0.10,    # 10% equipment fabricated in-situ
        propellant_isru_fraction=0.60,   # 60% propellant from lunar resources
    ),
    "aggressive": ISRUScenario(
        name="Aggressive ISRU",
        description="Mature ISRU: most materials local, only high-tech from Earth",
        structural_isru_fraction=0.92,
        life_support_isru_fraction=0.85,
        equipment_isru_fraction=0.20,
        propellant_isru_fraction=0.80,
    ),
}


# ============================================================
# 2. Sensitivity Analysis
# ============================================================

SENSITIVITY_PARAMS = {
    "elevator_capacity": {
        "base": 179_000,
        "range": [89_500, 134_250, 179_000, 223_750, 268_500],
        "unit": "t/yr/harbour",
        "description": "Annual capacity per Galactic Harbour",
        "target": ("const", "harbour_capacity_per_year"),
    },
    "rocket_payload": {
        "base": 125,
        "range": [75, 100, 125, 150, 175],
        "unit": "t/launch",
        "description": "Payload per Falcon Heavy launch",
        "target": ("assumptions", "rocket_payload_nominal"),
    },
    "max_launches_per_site": {
        "base": 100,
        "range": [25, 50, 100, 150, 200],
        "unit": "launches/yr/site",
        "description": "Max launch frequency per site",
        "target": ("assumptions", "max_launches_per_site_per_year"),
    },
    "cost_per_ton_elevator": {
        "base": 200_000,
        "range": [50_000, 100_000, 200_000, 300_000, 500_000],
        "unit": "USD/t",
        "description": "Elevator lift cost per ton",
        "target": ("assumptions", "cost_per_ton_elevator"),
    },
    "cost_per_rocket_launch": {
        "base": 250e6,
        "range": [100e6, 175e6, 250e6, 375e6, 500e6],
        "unit": "USD/launch",
        "description": "Cost per rocket launch",
        "target": ("assumptions", "cost_per_rocket_launch"),
    },
}


def run_sensitivity_analysis(
    param_name: str,
    param_values: List[float],
    isru_scenario: ISRUScenario = ISRU_SCENARIOS["no_isru"],
) -> List[Dict]:
    """Run sensitivity scan on one parameter. Returns list of result dicts."""
    target_info = SENSITIVITY_PARAMS[param_name]["target"]
    target_obj_name, target_attr = target_info  # ("const", "harbour_capacity_per_year") etc.

    results = []
    for val in param_values:
        const = ProblemConstants()
        assumptions = Assumptions()

        # Apply ISRU adjustment to total mass
        earth_mass = isru_scenario.earth_mass(const.total_materials)
        const.total_materials = earth_mass

        # Override the single parameter being tested on the correct target
        if target_obj_name == "const":
            setattr(const, target_attr, val)
        else:
            setattr(assumptions, target_attr, val)

        # Recompute derived total_elevator_capacity if harbour_capacity changed
        if target_attr == "harbour_capacity_per_year":
            const.total_elevator_capacity = 3 * const.harbour_capacity_per_year

        # Run model
        a = model_space_elevator_only(const, assumptions)
        b = model_rocket_only(const, assumptions)
        _, _, c = model_hybrid(const, assumptions, 0.5)

        results.append({
            "param_value": val,
            "space_elevator_cost": a.total_cost_usd,
            "space_elevator_years": a.total_years,
            "rocket_cost": b.total_cost_usd,
            "rocket_years": b.total_years,
            "hybrid_cost": c.total_cost_usd,
            "hybrid_years": c.total_years,
        })
    return results


def run_full_sensitivity_scan(
    isru_scenario: ISRUScenario = ISRU_SCENARIOS["no_isru"]
) -> Dict:
    """Run sensitivity analysis on all key parameters."""
    scan_results = {}
    for param_name, param_info in SENSITIVITY_PARAMS.items():
        scan_results[param_name] = {
            "description": param_info["description"],
            "base_value": param_info["base"],
            "unit": param_info["unit"],
            "results": run_sensitivity_analysis(
                param_name, param_info["range"],
                isru_scenario
            )
        }
    return scan_results


# ============================================================
# 3. ISRU-Enhanced Scenario Comparison
# ============================================================

def run_isru_comparison(isru_name: str = "moderate") -> Dict:
    """
    Run all three transport scenarios with ISRU-adjusted mass.
    """
    isru = ISRU_SCENARIOS[isru_name]
    const = ProblemConstants()
    const.total_materials = isru.earth_mass(const.total_materials)
    assumptions = Assumptions()

    result_a = model_space_elevator_only(const, assumptions)
    result_b = model_rocket_only(const, assumptions)
    _, _, result_c = model_hybrid(const, assumptions, 0.5)

    return {
        "isru_scenario": isru_name,
        "isru_fraction": isru.isru_fraction,
        "earth_mass_tons": const.total_materials,
        "space_elevator_only": asdict(result_a),
        "rocket_only": asdict(result_b),
        "hybrid_50pct": asdict(result_c),
    }


def run_all_isru_scenarios() -> Dict:
    """Run comparison across all ISRU scenarios."""
    results = {}
    for name in ISRU_SCENARIOS:
        results[name] = run_isru_comparison(name)
    return results


# ============================================================
# 4. Verification for Round 2
# ============================================================

def verify_round2(isru_results: Dict, sensitivity_results: Dict, all_isru: Dict) -> Dict:
    """Round 2 verification checks."""
    checks = []

    # ISRU: moderate scenario should reduce Earth mass
    moderate = isru_results
    earth_mass = moderate["earth_mass_tons"]
    isru_frac = moderate["isru_fraction"]

    checks.append({
        "name": "isru_earth_mass_less_than_100M",
        "passed": earth_mass < 100e6,
        "detail": f"earth_mass={earth_mass:.2e} t (ISRU fraction={isru_frac:.1%})"
    })
    checks.append({
        "name": "isru_fraction_positive",
        "passed": isru_frac > 0,
        "detail": f"isru_fraction={isru_frac:.2%}"
    })
    checks.append({
        "name": "isru_conservative_to_moderate_to_aggressive",
        "passed": (
            ISRU_SCENARIOS["conservative"].earth_mass_fraction >
            ISRU_SCENARIOS["moderate"].earth_mass_fraction >
            ISRU_SCENARIOS["aggressive"].earth_mass_fraction
        ),
        "detail": (
            f"conservative={ISRU_SCENARIOS['conservative'].earth_mass_fraction:.3f}, "
            f"moderate={ISRU_SCENARIOS['moderate'].earth_mass_fraction:.3f}, "
            f"aggressive={ISRU_SCENARIOS['aggressive'].earth_mass_fraction:.3f}"
        )
    })

    # Sensitivity: results should vary monotonically with parameter changes
    for param_name in SENSITIVITY_PARAMS:
        results_list = sensitivity_results.get(param_name, {}).get("results", [])
        if len(results_list) >= 2:
            # Check that elevator years change monotonically with capacity
            years = [r["space_elevator_years"] for r in results_list]
            # Check strictly decreasing if capacity increasing
            if param_name == "elevator_capacity":
                monotonic = all(years[i] >= years[i+1] for i in range(len(years)-1))
                checks.append({
                    "name": f"sensitivity_{param_name}_monotonic",
                    "passed": monotonic,
                    "detail": f"years={years}"
                })

    # Check key results are finite and positive
    se_cost = moderate["space_elevator_only"]["total_cost_usd"]
    r_cost = moderate["rocket_only"]["total_cost_usd"]
    h_cost = moderate["hybrid_50pct"]["total_cost_usd"]

    checks.append({
        "name": "isru_costs_positive",
        "passed": all(c > 0 for c in [se_cost, r_cost, h_cost]),
        "detail": f"SE={se_cost:.2e}, R={r_cost:.2e}, H={h_cost:.2e}"
    })

    # ISRU gap: aggressive should have notably lower Earth mass than no_isru
    gap = (
        ISRU_SCENARIOS["no_isru"].earth_mass(100e6) -
        ISRU_SCENARIOS["aggressive"].earth_mass(100e6)
    )
    checks.append({
        "name": "isru_aggressive_significant_reduction",
        "passed": gap > 50e6,  # aggressive should save >50M t vs no ISRU
        "detail": f"mass_saved={gap:.2e} t"
    })

    n_passed = sum(1 for c in checks if c["passed"])
    return {
        "verification_round": 2,
        "n_passed": n_passed,
        "n_total": len(checks),
        "all_passed": n_passed == len(checks),
        "checks": checks,
    }


# ============================================================
# 5. Main
# ============================================================

def print_comparison_table(results: Dict):
    """Print formatted comparison."""
    print("=" * 80)
    print(f"MCM 2026 Problem B — ISRU Comparison ({results['isru_scenario']})")
    print(f"ISRU Fraction: {results['isru_fraction']:.1%}")
    print(f"Earth Mass: {results['earth_mass_tons']:.2e} t")
    print("=" * 80)
    fmt = "{:<40} {:<20} {:<20} {:<20}"
    print(fmt.format("Metric", "Elevator Only", "Rocket Only", "Hybrid (50%)"))
    print("-" * 80)
    metrics = ["total_cost_usd", "total_years", "completion_year",
               "cost_per_ton", "n_launches", "avg_annual_throughput"]
    for key in metrics:
        a = results["space_elevator_only"].get(key, "N/A")
        b = results["rocket_only"].get(key, "N/A")
        c = results["hybrid_50pct"].get(key, "N/A")
        if isinstance(a, float):
            print(fmt.format(key, f"{a:,.2f}", f"{b:,.2f}", f"{c:,.2f}"))
        else:
            print(fmt.format(key, str(a), str(b), str(c)))
    print("=" * 80)


def print_sensitivity_summary(scan_results: Dict):
    """Print key sensitivity findings."""
    print("\n=== Sensitivity Analysis Summary ===")
    for param_name, info in scan_results.items():
        results = info["results"]
        years_se = [r["space_elevator_years"] for r in results]
        years_r = [r["rocket_years"] for r in results]
        print(f"\n{param_name} ({info['description']}):")
        print(f"  Base: {info['base_value']} {info['unit']}")
        print(f"  SE years range: {min(years_se):.0f} - {max(years_se):.0f}")
        print(f"  Rocket years range: {min(years_r):.0f} - {max(years_r):.0f}")


def print_all_isru_summary(all_isru: Dict):
    """Print ISRU scenario comparison."""
    print("\n" + "=" * 80)
    print("All ISRU Scenarios — Earth Mass & Timeline Summary")
    print("=" * 80)
    print(f"{'Scenario':<20} {'ISRU%':<10} {'Earth Mass':<15} {'SE Years':<12} {'Rocket Years':<12}")
    print("-" * 70)
    for name, data in all_isru.items():
        isru_pct = data["isru_fraction"] * 100
        mass = data["earth_mass_tons"]
        se_y = data["space_elevator_only"]["total_years"]
        r_y = data["rocket_only"]["total_years"]
        print(f"{name:<20} {isru_pct:<10.1f} {mass:<15.2e} {se_y:<12.1f} {r_y:<12.1f}")


if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    # 1. Run ISRU comparison (moderate as baseline)
    print("\n>>> ISRU Comparison: Moderate Scenario")
    moderate_isru = run_isru_comparison("moderate")
    print_comparison_table(moderate_isru)
    save_results(moderate_isru, os.path.join(output_dir, "round_002_isru_moderate.json"))

    # 2. Run all ISRU scenarios
    print("\n>>> All ISRU Scenarios")
    all_isru = run_all_isru_scenarios()
    print_all_isru_summary(all_isru)
    save_results(all_isru, os.path.join(output_dir, "round_002_all_isru.json"))

    # 3. Sensitivity analysis (no ISRU baseline for sensitivity)
    print("\n>>> Sensitivity Analysis")
    sensitivity_results = run_full_sensitivity_scan(ISRU_SCENARIOS["no_isru"])
    print_sensitivity_summary(sensitivity_results)
    save_results(sensitivity_results, os.path.join(output_dir, "round_002_sensitivity.json"))

    # 4. Sensitivity analysis WITH moderate ISRU
    print("\n>>> Sensitivity Analysis (with Moderate ISRU)")
    sens_isru = run_full_sensitivity_scan(ISRU_SCENARIOS["moderate"])
    save_results(sens_isru, os.path.join(output_dir, "round_002_sensitivity_isru.json"))

    # 5. Verification
    verification = verify_round2(moderate_isru, sensitivity_results, all_isru)
    print(f"\n>>> Verification: {verification['n_passed']}/{verification['n_total']} passed")
    for c in verification["checks"]:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")
    save_results(verification, os.path.join(output_dir, "verification_round_002.json"))
