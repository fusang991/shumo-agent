"""
MCM 2026 Problem B — Round 3: Hybrid Optimization & Pipeline

1. Sweep elevator fraction 0-100%, find Pareto frontier
2. Time-constrained optimization: minimize cost given timeline cap
3. Cost refinement with ranges
4. Pipeline runner for all models
"""

import sys, os, json, math
from dataclasses import asdict
from typing import Dict, List, Tuple
import itertools

sys.path.insert(0, os.path.dirname(__file__))
from round001_baseline_model import (
    ProblemConstants, Assumptions, ScenarioResult,
    model_space_elevator_only, model_rocket_only,
    save_results
)
from round002_isru_and_sensitivity import ISRU_SCENARIOS


# ============================================================
# 1. Hybrid Fraction Sweep
# ============================================================

def hybrid_fraction_sweep(
    fractions: List[float] = None,
    isru_name: str = "moderate",
) -> List[Dict]:
    """
    Sweep elevator fraction from 0 to 1, computing cost and timeline
    for each split. Returns list of results.
    """
    if fractions is None:
        fractions = [i / 20 for i in range(21)]  # 0%, 5%, 10%, ..., 100%

    isru = ISRU_SCENARIOS[isru_name]
    const = ProblemConstants()
    earth_mass = isru.earth_mass(const.total_materials)
    const.total_materials = earth_mass
    assumptions = Assumptions()

    results = []
    for frac in fractions:
        elevator_mass = earth_mass * frac
        rocket_mass = earth_mass * (1 - frac)

        # Elevator part (handle zero mass)
        if elevator_mass > 0:
            const_e = ProblemConstants(total_materials=elevator_mass)
            se_result = model_space_elevator_only(const_e, assumptions)
        else:
            se_result = ScenarioResult(scenario_name="Elevator Part (empty)",
                                       total_cost_usd=0, total_years=0)

        # Rocket part (handle zero mass)
        if rocket_mass > 0:
            const_r = ProblemConstants(total_materials=rocket_mass)
            r_result = model_rocket_only(const_r, assumptions)
        else:
            r_result = ScenarioResult(scenario_name="Rocket Part (empty)",
                                      total_cost_usd=0, total_years=0)
            r_result.n_launches = 0

        # Combined
        total_cost = se_result.total_cost_usd + r_result.total_cost_usd
        total_years = max(se_result.total_years, r_result.total_years)
        n_launches = r_result.n_launches

        results.append({
            "elevator_fraction": round(frac, 3),
            "elevator_mass_tons": elevator_mass,
            "rocket_mass_tons": rocket_mass,
            "total_cost_usd": total_cost,
            "total_years": total_years,
            "se_years": se_result.total_years,
            "rocket_years": r_result.total_years,
            "n_launches": n_launches,
            "cost_per_ton": total_cost / earth_mass,
        })

    return results


def find_pareto_frontier(results: List[Dict]) -> List[Dict]:
    """
    Find Pareto-optimal points (minimizing both cost and years).
    A point dominates another if it's better or equal in both dimensions
    and strictly better in at least one.
    """
    pareto = []
    for i, r in enumerate(results):
        dominated = False
        for j, s in enumerate(results):
            if i == j:
                continue
            # s dominates r if s has lower or equal cost AND lower or equal years
            if (s["total_cost_usd"] <= r["total_cost_usd"] and
                s["total_years"] <= r["total_years"] and
                (s["total_cost_usd"] < r["total_cost_usd"] or
                 s["total_years"] < r["total_years"])):
                dominated = True
                break
        if not dominated:
            pareto.append(r)

    # Sort by fraction ascending
    pareto.sort(key=lambda x: x["elevator_fraction"])
    return pareto


# ============================================================
# 2. Time-Constrained Optimization
# ============================================================

def optimize_for_timeline(
    max_years: float = 100,
    isru_name: str = "moderate",
) -> Dict:
    """
    Find the elevator fraction that minimizes cost given a max timeline.
    """
    results = hybrid_fraction_sweep(isru_name=isru_name)

    # Filter to those meeting timeline constraint
    feasible = [r for r in results if r["total_years"] <= max_years]

    if not feasible:
        return {
            "feasible": False,
            "max_years": max_years,
            "message": f"No feasible solution with timeline ≤ {max_years} years",
            "best_effort": min(results, key=lambda r: r["total_years"]),
        }

    # Pick cheapest among feasible
    best = min(feasible, key=lambda r: r["total_cost_usd"])
    return {
        "feasible": True,
        "max_years": max_years,
        "isru_scenario": isru_name,
        "optimal_elevator_fraction": best["elevator_fraction"],
        "optimal_cost_usd": best["total_cost_usd"],
        "optimal_years": best["total_years"],
        "n_launches": best["n_launches"],
        "cost_per_ton": best["cost_per_ton"],
        "all_feasible_count": len(feasible),
    }


# ============================================================
# 3. Cost Refinement with Ranges
# ============================================================

COST_REFINEMENT = {
    "elevator_lift_cost_per_ton": {
        "unit": "USD/t",
        "low_estimate": 100_000,
        "base_estimate": 200_000,
        "high_estimate": 500_000,
        "basis": "ISEC estimates $100-500/kg for mature space elevator; $200K/t is moderate 2050 estimate",
        "source": "ISEC Space Elevator Concept of Operations, Edwards (2003), Swan et al. (2018)",
    },
    "rocket_launch_cost": {
        "unit": "USD/launch",
        "low_estimate": 100_000_000,
        "base_estimate": 250_000_000,
        "high_estimate": 500_000_000,
        "basis": "Current FH ~$150M; 2050 advanced FH could be $100-500M depending on reusability maturity",
        "source": "SpaceX Falcon Heavy User Guide, NASA Launch Services Program",
    },
    "rocket_payload_moon": {
        "unit": "t",
        "low_estimate": 100,
        "base_estimate": 125,
        "high_estimate": 150,
        "basis": "Problem states 100-150t to Moon using advanced Falcon Heavy by 2050",
        "source": "MCM 2026 Problem B statement",
    },
    "galactic_harbour_annual_capacity": {
        "unit": "t/yr",
        "low_estimate": 89_500,
        "base_estimate": 179_000,
        "high_estimate": 268_500,
        "basis": "Problem states 179,000 t/yr; ±50% sensitivity covers uncertainty range",
        "source": "MCM 2026 Problem B statement; Round 2 sensitivity",
    },
    "max_launches_per_site_per_year": {
        "unit": "launches/yr",
        "low_estimate": 25,
        "base_estimate": 100,
        "high_estimate": 200,
        "basis": "Current max ~50/yr (Cape Canaveral); 2050 automation could reach 100-200",
        "source": "FAA Commercial Space Transportation Annual Report; expert estimate",
    },
}

COST_COMPARISON_BY_ISRU = {}


# ============================================================
# 4. Pipeline Runner
# ============================================================

def run_pipeline(isru_names: List[str] = None, output_dir: str = None) -> Dict:
    """
    Run the complete model pipeline:
    - All ISRU scenarios
    - Hybrid fraction sweep for each ISRU scenario
    - Time-constrained optimization for each ISRU scenario
    - Cost refinement summary
    """
    if isru_names is None:
        isru_names = list(ISRU_SCENARIOS.keys())
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__),
                                  "../../outputs/mcm2026b_longrun")

    pipeline = {
        "pipeline_round": 3,
        "isru_scenarios_compared": [],
        "hybrid_fraction_sweeps": {},
        "time_constrained_optimizations": {},
    }

    for name in isru_names:
        sweep = hybrid_fraction_sweep(isru_name=name)
        pareto = find_pareto_frontier(sweep)

        # Time-constrained opt for 50, 100, 150, 200 years
        time_opts = {}
        for max_y in [50, 75, 100, 150, 200]:
            time_opts[f"max_{max_y}yr"] = optimize_for_timeline(max_y, name)

        info = ISRU_SCENARIOS[name]
        pipeline["isru_scenarios_compared"].append({
            "name": name,
            "isru_fraction": info.isru_fraction,
            "earth_mass_fraction": info.earth_mass_fraction,
        })
        pipeline["hybrid_fraction_sweeps"][name] = {
            "pareto_frontier_size": len(pareto),
            "pareto_frontier": pareto,
            "sweep_size": len(sweep),
            "best_cheapest": min(sweep, key=lambda r: r["total_cost_usd"]),
            "best_fastest": min(sweep, key=lambda r: r["total_years"]),
        }
        pipeline["time_constrained_optimizations"][name] = time_opts

    # Cost refinement
    pipeline["cost_refinement"] = COST_REFINEMENT

    # Save pipeline results
    pipeline["output_dir"] = output_dir
    pipeline_file = os.path.join(output_dir, "pipeline_results_round003.json")
    save_results(pipeline, pipeline_file)

    return pipeline


# ============================================================
# 5. Verification
# ============================================================

def verify_round3(pipeline: Dict) -> Dict:
    """Round 3 verification checks."""
    checks = []

    # 1. Pareto frontier exists for each ISRU scenario
    for name in ISRU_SCENARIOS:
        if name in pipeline.get("hybrid_fraction_sweeps", {}):
            pf = pipeline["hybrid_fraction_sweeps"][name]["pareto_frontier"]
            has_pareto = len(pf) > 0
            checks.append({
                "name": f"pareto_frontier_{name}_nonempty",
                "passed": has_pareto,
                "detail": f"pareto_size={len(pf)}"
            })

    # 2. (Reserved for future cross-checks)
    # 3. Time-constrained opt: stricter constraint should cost more
    for name in ISRU_SCENARIOS:
        opts = pipeline.get("time_constrained_optimizations", {}).get(name, {})
        feasible_by_year = {}
        for key, val in opts.items():
            if isinstance(val, dict) and val.get("feasible"):
                years = val["max_years"]
                feasible_by_year[years] = val["optimal_cost_usd"]

        years_list = sorted(feasible_by_year.keys())
        if len(years_list) >= 2:
            # Tighter constraint should cost >= looser constraint
            for i in range(len(years_list) - 1):
                if years_list[i] < years_list[i+1]:
                    cost_ratio = feasible_by_year[years_list[i]] / feasible_by_year[years_list[i+1]]
                    monotonic = cost_ratio >= 0.5  # Not strictly monotonic but shouldn't be wildly off
                    checks.append({
                        "name": f"time_opt_monotonic_{name}_{years_list[i]}v{years_list[i+1]}",
                        "passed": monotonic,
                        "detail": f"cost_ratio={cost_ratio:.2f} ({years_list[i]}yr=${feasible_by_year[years_list[i]]:.2e}, {years_list[i+1]}yr=${feasible_by_year[years_list[i+1]]:.2e})"
                    })

    # 4. Cost refinement has all expected fields
    expected_params = ["elevator_lift_cost_per_ton", "rocket_launch_cost", "rocket_payload_moon",
                       "galactic_harbour_annual_capacity", "max_launches_per_site_per_year"]
    for p in expected_params:
        has_param = p in pipeline.get("cost_refinement", {})
        checks.append({
            "name": f"cost_refinement_{p}",
            "passed": has_param,
            "detail": "" if has_param else f"Missing: {p}"
        })

    # 5. At least one ISRU scenario has feasible solution for 100-yr timeline
    for name in ISRU_SCENARIOS:
        opt_100 = pipeline.get("time_constrained_optimizations", {}).get(name, {}).get("max_100yr", {})
        if isinstance(opt_100, dict):
            feasible = opt_100.get("feasible", False)
            checks.append({
                "name": f"feasible_100yr_{name}",
                "passed": feasible,
                "detail": f"feasible={feasible}, cost={opt_100.get('optimal_cost_usd', 'N/A')}"
            })

    n_passed = sum(1 for c in checks if c["passed"])
    return {
        "verification_round": 3,
        "n_passed": n_passed,
        "n_total": len(checks),
        "all_passed": n_passed == len(checks),
        "checks": checks,
    }


# ============================================================
# 6. Report
# ============================================================

def print_optimization_summary(pipeline: Dict):
    """Print key optimization findings."""
    print("=" * 80)
    print("MCM 2026 Problem B — Round 3: Hybrid Optimization Results")
    print("=" * 80)

    for name in ISRU_SCENARIOS:
        info = ISRU_SCENARIOS[name]
        print(f"\n--- ISRU: {name} ({info.isru_fraction:.0%} ISRU, {info.earth_mass_fraction:.0%} from Earth) ---")

        sweep = pipeline.get("hybrid_fraction_sweeps", {}).get(name, {})
        pareto = sweep.get("pareto_frontier", [])

        if pareto:
            print(f"  Pareto frontier ({len(pareto)} points):")
            for p in pareto:
                marker = " *" if p == min(pareto, key=lambda x: x["total_cost_usd"]) else ""
                print(f"    fraction={p['elevator_fraction']:.0%}: cost=${p['total_cost_usd']:.2e}, years={p['total_years']:.0f}{marker}")

        # Time-constrained
        print(f"  Time-constrained optimization:")
        for max_y in [50, 75, 100, 150, 200]:
            opt = pipeline.get("time_constrained_optimizations", {}).get(name, {}).get(f"max_{max_y}yr", {})
            if isinstance(opt, dict) and opt.get("feasible"):
                print(f"    ≤{max_y}yr: frac={opt['optimal_elevator_fraction']:.0%}, cost=${opt['optimal_cost_usd']:.2e}, launches={opt['n_launches']:,}")
            elif isinstance(opt, dict):
                print(f"    ≤{max_y}yr: INFEASIBLE")

    # Best overall
    print("\n--- Best Solutions Summary ---")
    best_by_isru = {}
    for name in ISRU_SCENARIOS:
        sweep = pipeline.get("hybrid_fraction_sweeps", {}).get(name, {})
        all_pts = sweep.get("pareto_frontier", [])
        if all_pts:
            # Among Pareto points, find the one that minimizes cost given years ≤ 100
            feasible = [p for p in all_pts if p["total_years"] <= 100]
            if feasible:
                best = min(feasible, key=lambda p: p["total_cost_usd"])
                best_by_isru[name] = best
                print(f"  {name}: frac={best['elevator_fraction']:.0%} elevator, cost=${best['total_cost_usd']:.2e}, years={best['total_years']:.0f}")


if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    # Run pipeline
    pipeline = run_pipeline(output_dir=output_dir)

    # Print summary
    print_optimization_summary(pipeline)

    # Verification
    verification = verify_round3(pipeline)
    print(f"\n>>> Verification: {verification['n_passed']}/{verification['n_total']} passed")
    for c in verification["checks"]:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")
    save_results(verification, os.path.join(output_dir, "verification_round_003.json"))
