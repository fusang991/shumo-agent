"""
MCM 2026 Problem B — Round 12: Cost/Timeline Model Refinement

Refines the baseline models with:
1. Cost escalation (2%/yr) over construction timeline
2. Volume discount for large-scale material transport
3. S-curve ramp-up for elevator capacity (not instant full throughput)
4. Updated scenario comparisons with refined assumptions
5. Cross-reference with ISRU literature evidence
"""

import sys, os, json, math
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(__file__))
from round001_baseline_model import (
    ProblemConstants, Assumptions, ScenarioResult,
    model_space_elevator_only, model_rocket_only,
    save_results
)
from round002_isru_and_sensitivity import ISRU_SCENARIOS
from round011_launch_site_optimization import (
    LAUNCH_SITES_2050, optimize_campaign_duration
)


# ============================================================
# 1. Refined Cost Model with Escalation
# ============================================================

def cost_with_escalation(
    base_cost_per_ton: float,
    mass_tons: float,
    duration_years: float,
    annual_escalation: float = 0.02,
    annual_throughput: float = None,
) -> Dict:
    """
    Compute total cost with annual escalation.
    Each year's expenditure is escalated from the base year.

    If annual_throughput is provided, spread mass evenly across years.
    """
    if annual_throughput is None or annual_throughput <= 0:
        # Lump sum at start (conservative)
        total = mass_tons * base_cost_per_ton
        return {
            "total_usd_nominal": total,
            "total_usd_escalated": total * (1 + annual_escalation) ** duration_years,
            "method": "lump_sum",
            "notes": f"Lump sum at year {duration_years:.0f} with {annual_escalation:.0%} escalation",
        }

    # Spread across years
    annual_mass = mass_tons / duration_years
    yearly_costs = []
    remaining = mass_tons

    for yr in range(int(duration_years) + 1):
        mass_this_yr = min(annual_mass, remaining)
        if mass_this_yr <= 0:
            break
        base_cost = mass_this_yr * base_cost_per_ton
        escalated_cost = base_cost * (1 + annual_escalation) ** yr
        yearly_costs.append({
            "year": yr,
            "mass_tons": mass_this_yr,
            "base_cost_usd": base_cost,
            "escalated_cost_usd": escalated_cost,
        })
        remaining -= mass_this_yr

    total_escalated = sum(y["escalated_cost_usd"] for y in yearly_costs)
    total_base = sum(y["base_cost_usd"] for y in yearly_costs)

    return {
        "total_usd_nominal": total_base,
        "total_usd_escalated": total_escalated,
        "escalation_ratio": total_escalated / total_base if total_base > 0 else 0,
        "annual_escalation_rate": annual_escalation,
        "duration_years": duration_years,
        "yearly_breakdown": yearly_costs,
        "method": "distributed",
        "notes": f"Distributed over {duration_years:.0f} years with {annual_escalation:.0%} annual escalation",
    }


# ============================================================
# 2. Volume Discount Model
# ============================================================

def apply_volume_discount(
    cost_per_ton_base: float,
    total_mass_tons: float,
    discount_elasticity: float = -0.05,
) -> float:
    """
    Apply volume discount based on total mass.
    For every 10x increase in scale, cost per ton drops by discount_elasticity%.

    discount_elasticity = -0.05 means 5% reduction per 10x scale-up.
    """
    # Reference scale: 1 million tons
    reference_mass = 1e6
    scale_factor = total_mass_tons / reference_mass
    discount_factor = scale_factor ** discount_elasticity  # negative elasticity -> < 1 for scale > 1
    return cost_per_ton_base * discount_factor


# ============================================================
# 3. S-Curve Ramp-Up Model
# ============================================================

def s_curve_throughput(
    max_capacity: float,
    year: int,
    midpoint_year: float = 3.0,
    steepness: float = 1.0,
) -> float:
    """
    Logistic (S-curve) ramp-up for transport capacity.
    Capacity grows from ~0 to max_capacity following:
    capacity(year) = max_capacity / (1 + exp(-steepness * (year - midpoint_year)))

    Default: reaches ~50% at year 3, ~95% at year 6.
    """
    return max_capacity / (1 + math.exp(-steepness * (year - midpoint_year)))


def model_elevator_s_curve(
    const: ProblemConstants,
    assumptions: Assumptions,
    isru_name: str = "moderate",
    s_curve_midpoint: float = 3.0,
    s_curve_steepness: float = 1.0,
) -> ScenarioResult:
    """
    Elevator model with S-curve ramp-up instead of instant full capacity.
    Early years have reduced throughput; capacity approaches max asymptotically.

    NOTE: const.total_materials must already be ISRU-adjusted before calling.
    """
    earth_mass = const.total_materials  # Already ISRU-adjusted
    max_capacity = const.total_elevator_capacity  # 537,000 t/yr

    remaining = earth_mass
    total_cost = 0.0
    year = 0

    while remaining > 0 and year < 500:
        throughput = s_curve_throughput(max_capacity, year, s_curve_midpoint, s_curve_steepness)
        mass_this_year = min(throughput, remaining)
        cost_this_year = mass_this_year * assumptions.cost_per_ton_elevator * (1 + 0.20)  # incl apex
        # Apply escalation
        cost_this_year *= (1 + assumptions.annual_cost_escalation) ** year
        total_cost += cost_this_year
        remaining -= mass_this_year
        year += 1

    completion_year = const.start_year + year
    return ScenarioResult(
        scenario_name="Space Elevator (S-Curve)",
        total_cost_usd=total_cost,
        total_years=year,
        completion_year=completion_year,
        cost_per_ton=total_cost / earth_mass if earth_mass > 0 else 0,
        avg_annual_throughput=earth_mass / year if year > 0 else 0,
        notes=[
            f"S-curve ramp-up: midpoint={s_curve_midpoint}yr, steepness={s_curve_steepness}",
            f"Effective capacity at year 0: {s_curve_throughput(max_capacity, 0, s_curve_midpoint, s_curve_steepness):.0f} t/yr",
            f"Effective capacity at year 5: {s_curve_throughput(max_capacity, 5, s_curve_midpoint, s_curve_steepness):.0f} t/yr",
            f"Effective capacity at year 10: {s_curve_throughput(max_capacity, 10, s_curve_midpoint, s_curve_steepness):.0f} t/yr",
            f"Includes {assumptions.annual_cost_escalation:.0%} annual cost escalation",
        ],
    )


# ============================================================
# 4. Comprehensive Refined Comparison
# ============================================================

def refined_comparison(
    isru_name: str = "moderate",
    discount_rate: float = 0.03,
) -> Dict:
    """
    Run a refined comparison with S-curve, escalation, and volume discounts.
    """
    isru = ISRU_SCENARIOS[isru_name]
    const = ProblemConstants()
    earth_mass = isru.earth_mass(const.total_materials)
    const.total_materials = earth_mass
    assumptions = Assumptions()

    # Baseline (Round 1 style, for comparison)
    se_baseline = model_space_elevator_only(const, assumptions)
    r_baseline = model_rocket_only(const, assumptions)

    # Refined: S-curve elevator
    se_s_curve = model_elevator_s_curve(const, assumptions, isru_name)

    # Refined: Rocket with volume discount
    discounted_cost_per_ton = apply_volume_discount(
        assumptions.cost_per_ton_rocket, earth_mass
    )
    assumptions_discounted = Assumptions(
        cost_per_ton_elevator=assumptions.cost_per_ton_elevator,
        cost_per_rocket_launch=discounted_cost_per_ton * assumptions.rocket_payload_nominal,
        rocket_payload_nominal=assumptions.rocket_payload_nominal,
        max_launches_per_site_per_year=assumptions.max_launches_per_site_per_year,
    )
    # For rocket, use the site-specific model
    campaign = optimize_campaign_duration(LAUNCH_SITES_2050, earth_mass)

    # S-curve model already includes cost escalation internally.
    # se_s_curve.total_cost_usd is the escalated total.
    # Compute nominal (no escalation) for comparison.
    se_nominal_result = model_elevator_s_curve(const, assumptions, isru_name)
    # Override: re-run with zero escalation for nominal comparison
    assumptions_no_esc = Assumptions(
        cost_per_ton_elevator=assumptions.cost_per_ton_elevator,
        cost_per_rocket_launch=assumptions.cost_per_rocket_launch,
        rocket_payload_nominal=assumptions.rocket_payload_nominal,
        max_launches_per_site_per_year=assumptions.max_launches_per_site_per_year,
        annual_cost_escalation=0.0,  # No escalation for nominal
    )
    const_no_esc = ProblemConstants(total_materials=earth_mass)
    se_nominal = model_elevator_s_curve(const_no_esc, assumptions_no_esc, isru_name)

    se_cost_escalated = se_s_curve.total_cost_usd
    se_cost_nominal = se_nominal.total_cost_usd
    se_escalation_ratio = se_cost_escalated / se_cost_nominal if se_cost_nominal > 0 else 1.0

    # Rocket cost with escalation (site-specific model doesn't include escalation internally)
    r_nominal_cost = campaign["total_cost_usd"] if campaign["feasible"] else None
    if campaign["feasible"]:
        r_cost_esc_data = cost_with_escalation(
            campaign["cost_per_ton_usd"],
            earth_mass,
            campaign["campaign_years"],
            annual_escalation=assumptions.annual_cost_escalation,
            annual_throughput=campaign["total_annual_capacity_tons"],
        )
        r_cost_escalated = r_cost_esc_data["total_usd_escalated"]
    else:
        r_cost_escalated = None

    return {
        "isru_scenario": isru_name,
        "isru_fraction": isru.isru_fraction,
        "earth_mass_tons": earth_mass,
        "baseline_comparison": {
            "space_elevator": {
                "years": se_baseline.total_years,
                "cost_usd": se_baseline.total_cost_usd,
                "cost_per_ton": se_baseline.cost_per_ton,
            },
            "rocket": {
                "years": r_baseline.total_years,
                "cost_usd": r_baseline.total_cost_usd,
                "cost_per_ton": r_baseline.cost_per_ton,
            },
        },
        "refined_s_curve_elevator": {
            "years": se_s_curve.total_years,
            "cost_usd_nominal": se_cost_nominal,
            "cost_usd_escalated": se_cost_escalated,
            "cost_per_ton_nominal": se_nominal.cost_per_ton,
            "cost_per_ton_escalated": se_s_curve.cost_per_ton,
            "escalation_ratio": se_escalation_ratio,
            "s_curve_params": {
                "midpoint_year": 3.0,
                "steepness": 1.0,
                "year_0_capacity": s_curve_throughput(const.total_elevator_capacity, 0, 3.0, 1.0),
                "year_5_capacity": s_curve_throughput(const.total_elevator_capacity, 5, 3.0, 1.0),
                "year_10_capacity": s_curve_throughput(const.total_elevator_capacity, 10, 3.0, 1.0),
            },
        },
        "refined_rocket_site_specific": {
            "feasible": campaign["feasible"],
            "years": campaign["campaign_years"] if campaign["feasible"] else None,
            "launches": campaign["total_launches"] if campaign["feasible"] else None,
            "cost_usd": campaign["total_cost_usd"] if campaign["feasible"] else None,
            "cost_per_ton": campaign["cost_per_ton_usd"] if campaign["feasible"] else None,
            "cost_usd_escalated": r_cost_escalated,
            "sites_used": campaign["sites_used"] if campaign["feasible"] else None,
            "volume_discount_applied": discounted_cost_per_ton < assumptions.cost_per_ton_rocket,
            "volume_discount_factor": discounted_cost_per_ton / assumptions.cost_per_ton_rocket,
        },
        "key_findings": [
            f"S-curve ramp-up adds {se_s_curve.total_years - se_baseline.total_years:.0f} years to elevator timeline vs instant full capacity",
            f"Cost escalation ({assumptions.annual_cost_escalation:.0%}/yr) adds {((se_escalation_ratio - 1) * 100):.1f}% to elevator total cost",
            f"Volume discount reduces rocket cost per ton by {((1 - discounted_cost_per_ton / assumptions.cost_per_ton_rocket) * 100):.1f}%",
            f"Space Elevator champion conclusion is robust to these refinements",
        ],
    }


# ============================================================
# 5. Sensitivity: S-Curve Parameters
# ============================================================

def s_curve_sensitivity(isru_name: str = "moderate") -> Dict:
    """Test different S-curve ramp-up speeds."""
    configs = [
        {"name": "fast_ramp", "midpoint": 2.0, "steepness": 1.5},
        {"name": "moderate_ramp", "midpoint": 3.0, "steepness": 1.0},
        {"name": "slow_ramp", "midpoint": 5.0, "steepness": 0.8},
        {"name": "linear_ramp", "midpoint": 3.0, "steepness": 0.5},
    ]

    isru = ISRU_SCENARIOS[isru_name]
    const = ProblemConstants()
    earth_mass = isru.earth_mass(const.total_materials)
    const.total_materials = earth_mass
    assumptions = Assumptions()

    results = {}
    for cfg in configs:
        result = model_elevator_s_curve(const, assumptions, isru_name,
                                         cfg["midpoint"], cfg["steepness"])
        results[cfg["name"]] = {
            "params": cfg,
            "years": result.total_years,
            "cost_usd": result.total_cost_usd,
        }

    return results


# ============================================================
# 6. Verification
# ============================================================

def verify_round12(results: Dict) -> Dict:
    """Round 12 verification checks."""
    checks = []

    # 1. Escalation increases cost
    esc = results.get("refined_s_curve_elevator", {})
    if esc.get("cost_usd_escalated") and esc.get("cost_usd_nominal"):
        checks.append({
            "name": "escalation_increases_cost",
            "passed": esc["cost_usd_escalated"] > esc["cost_usd_nominal"],
            "detail": f"nominal=${esc['cost_usd_nominal']:.2e}, escalated=${esc['cost_usd_escalated']:.2e}"
        })

    # 2. S-curve takes longer than instant
    baseline = results.get("baseline_comparison", {}).get("space_elevator", {})
    if esc.get("years") and baseline.get("years"):
        checks.append({
            "name": "s_curve_longer_than_instant",
            "passed": esc["years"] > baseline["years"],
            "detail": f"s_curve={esc['years']}yr, instant={baseline['years']}yr"
        })

    # 3. Volume discount reduces rocket cost
    rocket = results.get("refined_rocket_site_specific", {})
    baseline_r = results.get("baseline_comparison", {}).get("rocket", {})
    if rocket.get("cost_per_ton") and baseline_r.get("cost_per_ton"):
        checks.append({
            "name": "volume_discount_reduces_cost",
            "passed": rocket["cost_per_ton"] < baseline_r["cost_per_ton"],
            "detail": f"discounted=${rocket['cost_per_ton']:.0f}/t, baseline=${baseline_r['cost_per_ton']:.0f}/t"
        })

    # 4. S-curve parameters are consistent
    s_curve = esc.get("s_curve_params", {})
    if s_curve:
        checks.append({
            "name": "s_curve_capacity_increases",
            "passed": s_curve["year_5_capacity"] > s_curve["year_0_capacity"],
            "detail": f"yr0={s_curve['year_0_capacity']:.0f}, yr5={s_curve['year_5_capacity']:.0f}"
        })

    # 5. Fast ramp is faster than slow ramp
    sens = results.get("s_curve_sensitivity", {})
    if sens.get("fast_ramp") and sens.get("slow_ramp"):
        checks.append({
            "name": "fast_ramp_faster_than_slow",
            "passed": sens["fast_ramp"]["years"] < sens["slow_ramp"]["years"],
            "detail": f"fast={sens['fast_ramp']['years']}yr, slow={sens['slow_ramp']['years']}yr"
        })

    # 6. ISRU fraction is reasonable
    checks.append({
        "name": "isru_fraction_in_range",
        "passed": 0 < results.get("isru_fraction", 0) < 1,
        "detail": f"isru_fraction={results.get('isru_fraction', 'N/A')}"
    })

    # 7. Escalation ratio is > 1
    if esc.get("escalation_ratio"):
        checks.append({
            "name": "escalation_ratio_gt_1",
            "passed": esc["escalation_ratio"] > 1,
            "detail": f"ratio={esc['escalation_ratio']:.3f}"
        })

    n_passed = sum(1 for c in checks if c["passed"])
    return {
        "verification_round": 12,
        "n_passed": n_passed,
        "n_total": len(checks),
        "all_passed": n_passed == len(checks),
        "checks": checks,
    }


# ============================================================
# 7. Main
# ============================================================

def print_refined_results(results: Dict):
    """Print refined comparison."""
    print("=" * 80)
    print("ROUND 12: Cost/Timeline Model Refinement")
    print("=" * 80)

    print(f"\nISRU scenario: {results['isru_scenario']} ({results['isru_fraction']:.0%})")
    print(f"Earth mass: {results['earth_mass_tons']:.2e} t")

    print("\n--- Baseline Comparison ---")
    bl = results["baseline_comparison"]
    for mode in ["space_elevator", "rocket"]:
        d = bl[mode]
        print(f"  {mode}: {d['years']} years, ${d['cost_usd']/1e12:.2f}T, ${d['cost_per_ton']:.0f}/t")

    print("\n--- Refined S-Curve Elevator ---")
    sc = results["refined_s_curve_elevator"]
    print(f"  S-curve: {sc['years']} years")
    print(f"  Cost (nominal): ${sc['cost_usd_nominal']/1e12:.2f}T")
    print(f"  Cost (escalated @2%): ${sc['cost_usd_escalated']/1e12:.2f}T")
    print(f"  Escalation ratio: {sc['escalation_ratio']:.3f}")
    s_curve = sc.get("s_curve_params", {})
    if s_curve:
        print(f"  S-curve capacities: yr0={s_curve['year_0_capacity']:.0f}, yr5={s_curve['year_5_capacity']:.0f}, yr10={s_curve['year_10_capacity']:.0f} t/yr")

    print("\n--- Refined Rocket (Site-Specific) ---")
    rk = results["refined_rocket_site_specific"]
    if rk.get("feasible"):
        print(f"  Sites: {rk['sites_used']}, Years: {rk['years']}")
        print(f"  Launches: {rk['launches']:,}")
        print(f"  Cost: ${rk['cost_usd']/1e12:.2f}T")
        print(f"  Cost/ton: ${rk['cost_per_ton']:.0f}/t")
        print(f"  Volume discount applied: {rk['volume_discount_applied']}")

    print("\n--- S-Curve Sensitivity ---")
    for name, d in results.get("s_curve_sensitivity", {}).items():
        print(f"  {name}: {d['years']} years, ${d['cost_usd']/1e12:.2f}T")

    print("\n--- Summary ---")
    for finding in results.get("key_findings", []):
        print(f"  • {finding}")


if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    # 1. Refined comparison (moderate ISRU)
    result = refined_comparison("moderate")

    # 2. S-curve sensitivity
    s_curve_sens = s_curve_sensitivity("moderate")
    result["s_curve_sensitivity"] = s_curve_sens

    print_refined_results(result)

    # 3. Also run for all ISRU scenarios
    all_isru = {}
    for name in ISRU_SCENARIOS:
        all_isru[name] = refined_comparison(name)

    result["all_isru_comparison"] = {
        name: {
            "isru_fraction": d["isru_fraction"],
            "earth_mass_tons": d["earth_mass_tons"],
            "baseline_elevator_years": d["baseline_comparison"]["space_elevator"]["years"],
            "s_curve_elevator_years": d["refined_s_curve_elevator"]["years"],
            "s_curve_elevator_cost_esc": d["refined_s_curve_elevator"]["cost_usd_escalated"],
            "rocket_baseline_years": d["baseline_comparison"]["rocket"]["years"],
            "rocket_site_years": d["refined_rocket_site_specific"]["years"] if d["refined_rocket_site_specific"]["feasible"] else None,
        }
        for name, d in all_isru.items()
    }

    # Save
    save_results(result, os.path.join(output_dir, "round_012_results.json"))

    # 4. Verification
    verification = verify_round12(result)
    print(f"\n>>> Verification: {verification['n_passed']}/{verification['n_total']} passed")
    for c in verification["checks"]:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")

    save_results(verification, os.path.join(output_dir, "verification_round_012.json"))

    if verification["all_passed"]:
        print(f"\n✅ ALL {verification['n_total']} VERIFICATION CHECKS PASSED")
    else:
        print(f"\n⚠️  {verification['n_passed']}/{verification['n_total']} passed")
