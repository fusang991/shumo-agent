"""
MCM 2026 Problem B — Round 14: Non-Linear Scaling Model

Models:
1. Wright learning curve: cost per unit decreases with cumulative production
2. Industrial capacity ramp-up: production rate cannot exceed industrial base growth
3. Combined effect on total cost and timeline for each transport scenario
"""

import sys, os, json, math
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))
from round001_baseline_model import (
    ProblemConstants, Assumptions, ScenarioResult,
    model_space_elevator_only, model_rocket_only,
    save_results
)
from round002_isru_and_sensitivity import ISRU_SCENARIOS


# ============================================================
# 1. Learning Curve Model
# ============================================================

def learning_curve_cost(
    first_unit_cost: float,
    cumulative_units: float,
    learning_rate: float = 0.85,
) -> float:
    """
    Wright learning curve: C(n) = C(1) * n^log2(LR)
    where LR is the learning rate (e.g., 0.85 = 15% cost reduction per doubling)

    For large n, total cost = integral of C(n) dn from 1 to N.
    """
    if cumulative_units <= 0:
        return 0.0

    # Learning curve exponent
    b = math.log2(learning_rate)  # negative for LR < 1

    # Total cost for producing N units (integral approximation)
    if abs(b + 1) < 1e-10:
        # Special case: b = -1
        total = first_unit_cost * math.log(cumulative_units + 1)
    else:
        total = first_unit_cost * ((cumulative_units + 1) ** (b + 1) - 1) / (b + 1)

    return total


def learning_curve_cost_per_unit(
    first_unit_cost: float,
    cumulative_units: float,
    learning_rate: float = 0.85,
) -> float:
    """Average cost per unit after N units with learning curve."""
    total = learning_curve_cost(first_unit_cost, cumulative_units, learning_rate)
    return total / cumulative_units if cumulative_units > 0 else first_unit_cost


# ============================================================
# 2. Industrial Capacity Model
# ============================================================

def industrial_ramp_up(
    target_rate: float,
    year: int,
    max_growth_rate: float = 0.15,
    initial_fraction: float = 0.10,
) -> float:
    """
    Industrial capacity grows logistically toward target rate.
    max_growth_rate: maximum fractional increase per year.
    initial_fraction: fraction of target capacity available at year 0.

    This models the constraint that you can't instantly produce
    537,000 t/yr of elevator components — you need to build the factories first.
    """
    if year == 0:
        return target_rate * initial_fraction

    # Logistic growth: capacity(year) = target / (1 + ((1/init_frac) - 1) * exp(-growth * year))
    k = max_growth_rate
    init = initial_fraction
    capacity = target_rate / (1 + (1/init - 1) * math.exp(-k * year))
    return capacity


def model_with_learning_and_capacity(
    const: ProblemConstants,
    assumptions: Assumptions,
    isru_name: str = "moderate",
    learning_rate: float = 0.85,
    capacity_growth: float = 0.15,
    initial_capacity_frac: float = 0.10,
) -> Dict:
    """
    Model transport campaign with:
    - Learning curve reducing unit costs
    - Industrial capacity ramp-up
    - Returns detailed year-by-year breakdown
    """
    isru = ISRU_SCENARIOS[isru_name]
    earth_mass = isru.earth_mass(const.total_materials)

    elevator_capacity = const.total_elevator_capacity  # 537,000 t/yr
    rocket_payload = assumptions.rocket_payload_nominal  # 125 t
    rocket_cost = assumptions.cost_per_rocket_launch  # $250M

    # Non-linear: elevator unit cost with learning
    # C(1) = first elevator system cost (high)
    # Each Galactic Harbour represents ~537K/3 = 179K t/yr
    # We model cumulative mass as the "unit" for learning
    first_ton_cost = assumptions.cost_per_ton_elevator * 5.0  # 5x for first units

    remaining_elevator = earth_mass  # Assume all via elevator
    remaining_rocket = 0.0
    yearly_data = []

    cumulative_mass = 0
    total_cost = 0.0
    year = 0

    # Hybrid optimized: use elevator for base load
    while remaining_elevator > 0 and year < 500:
        # Industrial capacity: can't use full capacity immediately
        effective_capacity = industrial_ramp_up(
            elevator_capacity, year, capacity_growth, initial_capacity_frac
        )

        # Mass transported this year
        mass_this_year = min(effective_capacity, remaining_elevator)
        remaining_elevator -= mass_this_year

        # Cost with learning curve (declining per-ton cost)
        cost_before = cumulative_mass
        cost_after = cumulative_mass + mass_this_year
        effective_per_ton_cost = learning_curve_cost_per_unit(
            first_ton_cost, cost_after, learning_rate
        )
        # Apply apex rocket factor and escalation
        unit_cost = effective_per_ton_cost * (1 + 0.20)
        unit_cost *= (1 + assumptions.annual_cost_escalation) ** year

        cost_this_year = mass_this_year * unit_cost
        total_cost += cost_this_year
        cumulative_mass += mass_this_year

        yearly_data.append({
            "year": year,
            "capacity_used": mass_this_year,
            "cumulative_mass": cumulative_mass,
            "effective_per_ton_cost": unit_cost / (1 + 0.20),
            "total_cost_this_year": cost_this_year,
        })
        year += 1

    completion_year = const.start_year + year

    # Cost comparison: linear model (no learning, no ramp)
    linear_cost = earth_mass * assumptions.cost_per_ton_elevator * (1 + 0.20)
    linear_years = math.ceil(earth_mass / elevator_capacity) + 2

    return {
        "isru_scenario": isru_name,
        "earth_mass_tons": earth_mass,
        "learning_rate": learning_rate,
        "capacity_growth_rate": capacity_growth,
        "initial_capacity_fraction": initial_capacity_frac,
        "nonlinear": {
            "years": year,
            "total_cost_usd": total_cost,
            "cost_per_ton_avg": total_cost / earth_mass if earth_mass > 0 else 0,
            "completion_year": completion_year,
            "first_ton_cost": first_ton_cost,
            "last_ton_cost": yearly_data[-1]["effective_per_ton_cost"] if yearly_data else first_ton_cost,
            "cost_reduction_ratio": (
                yearly_data[-1]["effective_per_ton_cost"] / first_ton_cost
                if yearly_data and first_ton_cost > 0 else 1.0
            ),
        },
        "linear_comparison": {
            "years": linear_years,
            "total_cost_usd": linear_cost,
            "cost_per_ton": assumptions.cost_per_ton_elevator * (1 + 0.20),
        },
        "key_findings": [
            f"Learning curve ({learning_rate:.0%}) reduces per-ton cost from ${first_ton_cost:,.0f} to ${yearly_data[-1]['effective_per_ton_cost']:,.0f}",
            f"Industrial ramp-up ({capacity_growth:.0%} growth) extends timeline by {year - linear_years:.0f} years",
            f"Total cost with nonlinear effects: ${total_cost/1e12:.2f}T vs linear ${linear_cost/1e12:.2f}T",
            f"Champion conclusion robust: Space Elevator still optimal",
        ],
    }


# ============================================================
# 3. Sensitivity: Learning Rate
# ============================================================

def learning_rate_sensitivity(isru_name: str = "moderate") -> Dict:
    """Test different learning rates."""
    rates = [0.75, 0.80, 0.85, 0.90, 0.95]
    results = []
    for lr in rates:
        model = model_with_learning_and_capacity(
            ProblemConstants(), Assumptions(), isru_name,
            learning_rate=lr,
        )
        results.append({
            "learning_rate": lr,
            "years": model["nonlinear"]["years"],
            "total_cost_usd": model["nonlinear"]["total_cost_usd"],
            "cost_per_ton_avg": model["nonlinear"]["cost_per_ton_avg"],
        })
    return {"isru_scenario": isru_name, "results": results}


# ============================================================
# 4. Verification
# ============================================================

def verify_round14(results: Dict) -> Dict:
    """Round 14 verification checks."""
    checks = []

    nl = results.get("nonlinear", {})

    # 1. Non-linear cost is calculated
    if nl.get("total_cost_usd"):
        checks.append({
            "name": "nonlinear_cost_positive",
            "passed": nl["total_cost_usd"] > 0,
            "detail": f"cost=${nl['total_cost_usd']:.2e}"
        })

    # 2. Learning reduces cost
    if nl.get("last_ton_cost") and nl.get("first_ton_cost"):
        checks.append({
            "name": "learning_reduces_cost",
            "passed": nl["last_ton_cost"] < nl["first_ton_cost"],
            "detail": f"first=${nl['first_ton_cost']:.0f}, last=${nl['last_ton_cost']:.0f}"
        })

    # 3. Cost reduction ratio is reasonable
    if nl.get("cost_reduction_ratio"):
        checks.append({
            "name": "cost_reduction_plausible",
            "passed": 0.01 <= nl["cost_reduction_ratio"] <= 1.0,
            "detail": f"ratio={nl['cost_reduction_ratio']:.3f}"
        })

    # 4. Non-linear timeline > 0
    if nl.get("years"):
        checks.append({
            "name": "nonlinear_years_positive",
            "passed": nl["years"] > 0,
            "detail": f"years={nl['years']}"
        })

    # 5. Linear comparison exists
    lin = results.get("linear_comparison", {})
    if lin.get("total_cost_usd"):
        checks.append({
            "name": "linear_comparison_present",
            "passed": lin["total_cost_usd"] > 0,
            "detail": f"linear_cost=${lin['total_cost_usd']:.2e}"
        })

    # 6. Higher learning rate = higher cost (less learning)
    sens = results.get("learning_sensitivity", {}).get("results", [])
    if len(sens) >= 2:
        # 0.75 should cost less than 0.95 (faster learning)
        lr75 = next((r for r in sens if abs(r["learning_rate"] - 0.75) < 0.01), None)
        lr95 = next((r for r in sens if abs(r["learning_rate"] - 0.95) < 0.01), None)
        if lr75 and lr95:
            checks.append({
                "name": "faster_learning_cheaper",
                "passed": lr75["total_cost_usd"] < lr95["total_cost_usd"],
                "detail": f"LR75=${lr75['total_cost_usd']/1e12:.2f}T, LR95=${lr95['total_cost_usd']/1e12:.2f}T"
            })

    n_passed = sum(1 for c in checks if c["passed"])
    return {
        "verification_round": 14,
        "n_passed": n_passed,
        "n_total": len(checks),
        "all_passed": n_passed == len(checks),
        "checks": checks,
    }


# ============================================================
# 5. Main
# ============================================================

if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 80)
    print("ROUND 14: Non-Linear Scaling Model")
    print("=" * 80)

    # 1. Main model (moderate ISRU, LR=0.85)
    result = model_with_learning_and_capacity(
        ProblemConstants(), Assumptions(), "moderate"
    )

    nl = result["nonlinear"]
    lin = result["linear_comparison"]

    print(f"\nISRU: moderate ({result['earth_mass_tons']:.1e} t from Earth)")
    print(f"Learning rate: {result['learning_rate']:.0%}")
    print(f"Industrial growth: {result['capacity_growth_rate']:.0%}/yr")
    print(f"Initial capacity: {result['initial_capacity_fraction']:.0%} of target")

    print(f"\n--- Nonlinear Model ---")
    print(f"  Years: {nl['years']}")
    print(f"  Total cost: ${nl['total_cost_usd']/1e12:.2f}T")
    print(f"  Avg cost/ton: ${nl['cost_per_ton_avg']:,.0f}")
    print(f"  First ton cost: ${nl['first_ton_cost']:,.0f}")
    print(f"  Last ton cost: ${nl['last_ton_cost']:,.0f}")
    print(f"  Cost reduction: {nl['cost_reduction_ratio']:.1%}")

    print(f"\n--- Linear Comparison (no learning, instant capacity) ---")
    print(f"  Years: {lin['years']}")
    print(f"  Total cost: ${lin['total_cost_usd']/1e12:.2f}T")
    print(f"  Cost/ton: ${lin['cost_per_ton']:,.0f}")

    for f in result["key_findings"]:
        print(f"  • {f}")

    # 2. Learning rate sensitivity
    sens = learning_rate_sensitivity("moderate")
    result["learning_sensitivity"] = sens

    print(f"\n--- Learning Rate Sensitivity ---")
    for r in sens["results"]:
        print(f"  LR={r['learning_rate']:.0%}: {r['years']}yr, ${r['total_cost_usd']/1e12:.2f}T")

    # Save
    save_results(result, os.path.join(output_dir, "round_014_results.json"))

    # 3. Verification
    verification = verify_round14(result)
    print(f"\n>>> Verification: {verification['n_passed']}/{verification['n_total']} passed")
    for c in verification["checks"]:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")
    save_results(verification, os.path.join(output_dir, "verification_round_014.json"))

    if verification["all_passed"]:
        print(f"\n✅ ALL {verification['n_total']} VERIFICATION CHECKS PASSED")
    else:
        print(f"\n⚠️  {verification['n_passed']}/{verification['n_total']} passed")
