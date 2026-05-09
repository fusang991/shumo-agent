"""
MCM 2026 Problem B — Moon Colony Transport Model
Round 1: Variable definitions, unit system, basic assumptions, cost/timeline formulas

This module defines the foundational modeling framework. All subsequent rounds
build on these variable definitions and assumptions.
"""

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple
import json, math, os

# ============================================================
# 1. Unit System
# ============================================================
# Mass: metric tons (t)
# Cost: US dollars (USD)
# Time: years (yr), with sub-units of months and days
# Rate: t/yr, launches/yr
# Distance: kilometers (km)

# ============================================================
# 2. Constants and Known Inputs
# ============================================================

@dataclass
class ProblemConstants:
    """Known inputs from the problem statement."""
    # Colony
    colony_population: float = 100_000        # persons
    total_materials: float = 100e6            # metric tons (100 million)

    # Space Elevator System (3 Galactic Harbours)
    n_harbours: int = 3
    harbour_capacity_per_year: float = 179_000  # t/yr per harbour
    total_elevator_capacity: float = 3 * 179_000  # t/yr

    # Rocket parameters (advanced Falcon Heavy by 2050)
    rocket_payload_min: float = 100           # t per launch
    rocket_payload_max: float = 150           # t per launch
    n_rocket_sites: int = 10

    # Time
    start_year: int = 2050

    # Water
    water_per_person_per_year_estimate: float = 0.0  # to be determined in later rounds

    # Environmental
    rocket_co2_per_launch_estimate: float = 0.0  # to be determined


@dataclass
class Assumptions:
    """
    Key modeling assumptions for Round 1.
    Each assumption is documented with its basis and sensitivity risk.
    """
    # === Cost Assumptions ===
    # Space elevator: $/t lifted to GEO/apex
    # Source: ISEC space elevator cost estimates, $100-500/kg → $100K-500K/t
    # Adopted: $200K/t (mid-range for advanced 2050 system)
    cost_per_ton_elevator: float = 200_000       # USD/t

    # Rocket: $/launch for advanced Falcon Heavy by 2050
    # Current FH: ~$150M for 64t to LEO. By 2050, assume cost reduction
    # and higher payload (100-150t to Moon per problem statement)
    # Adopted: $250M/launch (mid-range with 2050 advancement)
    cost_per_rocket_launch: float = 250e6        # USD/launch

    # Rocket payload per launch (adopted nominal value)
    rocket_payload_nominal: float = 125          # t (midpoint of 100-150 range)

    # Max launches per site per year
    # Current max: ~30-50/yr for high-activity sites
    # By 2050: assume up to 100/yr with automation and reusability
    max_launches_per_site_per_year: int = 100

    # === Timeline Assumptions ===
    # Construction period: when using space elevators, assume
    # a ramp-up period before full capacity is reached
    elevator_ramp_up_years: float = 2.0          # years to reach full capacity

    # Rocket operational preparation
    rocket_prep_years: float = 1.0               # years to set up launch campaign

    # === Operational Assumptions (perfect conditions) ===
    elevator_availability: float = 1.0           # 1.0 = 100% uptime
    rocket_reliability: float = 1.0              # 1.0 = 100% success rate
    tether_sway_factor: float = 0.0              # 0 = no sway impact

    # === Cost escalation ===
    annual_cost_escalation: float = 0.02         # 2% annual cost escalation

    @property
    def cost_per_ton_rocket(self) -> float:
        """Cost per ton via rocket (nominal payload)."""
        return self.cost_per_rocket_launch / self.rocket_payload_nominal

    @property
    def elevator_cost_ratio(self) -> float:
        """Ratio of rocket cost/t to elevator cost/t."""
        return self.cost_per_ton_rocket / self.cost_per_ton_elevator


# ============================================================
# 3. Scenario Definitions
# ============================================================

@dataclass
class ScenarioResult:
    """Structured output for one transport scenario."""
    scenario_name: str
    total_cost_usd: float = 0.0
    total_years: float = 0.0
    completion_year: int = 0
    n_launches: int = 0
    n_sites_used: int = 0
    cost_per_ton: float = 0.0
    avg_annual_throughput: float = 0.0
    notes: List[str] = field(default_factory=list)
    sub_components: Dict[str, float] = field(default_factory=dict)


# ============================================================
# 4. Core Models
# ============================================================

def model_space_elevator_only(
    const: ProblemConstants,
    assumptions: Assumptions
) -> ScenarioResult:
    """
    Scenario A: Three Galactic Harbours only.
    All 100M tons shipped via space elevator + rocket from apex to Moon.
    """
    result = ScenarioResult(scenario_name="Space Elevator Only")

    total_capacity = const.total_elevator_capacity  # t/yr
    years_needed = math.ceil(const.total_materials / total_capacity)

    # Including ramp-up
    total_years = years_needed + assumptions.elevator_ramp_up_years

    # Cost: elevator lift cost + rocket from apex to Moon
    # Assume apex-to-Moon rocket cost is ~20% of Earth-to-Moon rocket cost
    # (due to no atmospheric drag, lower delta-v from GEO/apex)
    apex_rocket_cost_frac = 0.20
    cost_per_ton_total = assumptions.cost_per_ton_elevator * (1 + apex_rocket_cost_frac)

    total_cost = const.total_materials * cost_per_ton_total

    result.total_cost_usd = total_cost
    result.total_years = total_years
    result.completion_year = const.start_year + int(total_years)
    result.cost_per_ton = cost_per_ton_total
    result.avg_annual_throughput = total_capacity
    result.sub_components = {
        "elevator_lift_cost": const.total_materials * assumptions.cost_per_ton_elevator,
        "apex_to_moon_rocket_cost": const.total_materials * assumptions.cost_per_ton_elevator * apex_rocket_cost_frac,
        "effective_annual_capacity": total_capacity,
    }
    result.notes = [
        f"Perfect conditions: {total_capacity:.0f} t/yr sustained",
        f"Apex rocket cost estimated at {apex_rocket_cost_frac*100:.0f}% of elevator lift cost",
        "No atmospheric pollution from elevator operations",
        f"Ramp-up: {assumptions.elevator_ramp_up_years:.0f} years",
    ]
    return result


def model_rocket_only(
    const: ProblemConstants,
    assumptions: Assumptions,
    n_sites_to_use: Optional[int] = None
) -> ScenarioResult:
    """
    Scenario B: Traditional rockets only.
    All 100M tons shipped via rocket launches from selected sites.
    """
    result = ScenarioResult(scenario_name="Rocket Only")

    if n_sites_to_use is None:
        n_sites_to_use = const.n_rocket_sites

    payload_per_launch = assumptions.rocket_payload_nominal
    launches_needed = math.ceil(const.total_materials / payload_per_launch)
    max_launches_per_year = n_sites_to_use * assumptions.max_launches_per_site_per_year
    years_needed = math.ceil(launches_needed / max_launches_per_year)

    total_years = years_needed + assumptions.rocket_prep_years
    total_cost = launches_needed * assumptions.cost_per_rocket_launch
    cost_per_ton = total_cost / const.total_materials

    result.total_cost_usd = total_cost
    result.total_years = total_years
    result.completion_year = const.start_year + int(total_years)
    result.n_launches = launches_needed
    result.n_sites_used = n_sites_to_use
    result.cost_per_ton = cost_per_ton
    result.avg_annual_throughput = launches_needed / years_needed * payload_per_launch
    result.sub_components = {
        "launches_needed": launches_needed,
        "max_launches_per_year": max_launches_per_year,
        "payload_per_launch": payload_per_launch,
        "n_sites_used": n_sites_to_use,
    }
    result.notes = [
        f"{launches_needed:,} launches at {payload_per_launch:.0f} t each",
        f"{n_sites_to_use} launch sites × {assumptions.max_launches_per_site_per_year} launches/yr/site",
        "Significant atmospheric pollution from rocket exhaust",
        f"Prep time: {assumptions.rocket_prep_years:.0f} year(s)",
    ]
    return result


def model_hybrid(
    const: ProblemConstants,
    assumptions: Assumptions,
    elevator_fraction: float = 0.5
) -> Tuple[ScenarioResult, ScenarioResult, ScenarioResult]:
    """
    Scenario C: Combination of space elevator and rockets.
    elevator_fraction: fraction of total materials sent via space elevator.

    Returns (elevator_part, rocket_part, combined_result).
    """
    # ---- Split the load ----
    elevator_mass = const.total_materials * elevator_fraction
    rocket_mass = const.total_materials * (1 - elevator_fraction)

    # ---- Elevator part ----
    elevator_const = ProblemConstants(
        total_materials=elevator_mass,
    )
    elevator_result = model_space_elevator_only(elevator_const, assumptions)
    elevator_result.scenario_name = "Hybrid - Elevator Part"

    # ---- Rocket part ----
    rocket_const = ProblemConstants(
        total_materials=rocket_mass,
    )
    rocket_result = model_rocket_only(rocket_const, assumptions)
    rocket_result.scenario_name = "Hybrid - Rocket Part"

    # ---- Combined ----
    combined = ScenarioResult(scenario_name="Hybrid (Combined)")
    combined.total_cost_usd = elevator_result.total_cost_usd + rocket_result.total_cost_usd
    combined.total_years = max(elevator_result.total_years, rocket_result.total_years)
    combined.completion_year = const.start_year + int(combined.total_years)
    combined.n_launches = rocket_result.n_launches
    combined.n_sites_used = rocket_result.n_sites_used
    combined.cost_per_ton = combined.total_cost_usd / const.total_materials
    combined.avg_annual_throughput = const.total_materials / combined.total_years
    combined.sub_components = {
        "elevator_fraction": elevator_fraction,
        "elevator_mass_tons": elevator_mass,
        "rocket_mass_tons": rocket_mass,
        "elevator_cost": elevator_result.total_cost_usd,
        "rocket_cost": rocket_result.total_cost_usd,
        "elevator_years": elevator_result.total_years,
        "rocket_years": rocket_result.total_years,
    }
    combined.notes = [
        f"Elevator handles {elevator_fraction*100:.0f}% ({elevator_mass:.1e} t)",
        f"Rockets handle {(1-elevator_fraction)*100:.0f}% ({rocket_mass:.1e} t)",
        "Parallel operations reduce total timeline vs rocket-only",
    ]
    return elevator_result, rocket_result, combined


# ============================================================
# 5. Comparison and Reporting
# ============================================================

def run_baseline_comparison(
    const: Optional[ProblemConstants] = None,
    assumptions: Optional[Assumptions] = None
) -> Dict:
    """Run all three scenarios and return comparison."""
    if const is None:
        const = ProblemConstants()
    if assumptions is None:
        assumptions = Assumptions()

    result_a = model_space_elevator_only(const, assumptions)
    result_b = model_rocket_only(const, assumptions)
    _, _, result_c = model_hybrid(const, assumptions, elevator_fraction=0.5)

    return {
        "problem": "2026_MCM_Problem_B",
        "round": 1,
        "scenarios": {
            "space_elevator_only": asdict(result_a),
            "rocket_only": asdict(result_b),
            "hybrid_50pct": asdict(result_c),
        },
        "assumptions": asdict(assumptions),
        "constants": asdict(const),
    }


def print_comparison_table(results: Dict):
    """Pretty-print comparison."""
    print("=" * 80)
    print("MCM 2026 Problem B — Baseline Comparison (Round 1)")
    print("=" * 80)
    print(f"{'Metric':<40} {'Elevator Only':<20} {'Rocket Only':<20} {'Hybrid (50%)':<20}")
    print("-" * 80)
    for key in ["total_cost_usd", "total_years", "completion_year",
                "cost_per_ton", "n_launches", "avg_annual_throughput"]:
        a = results["scenarios"]["space_elevator_only"].get(key, "N/A")
        b = results["scenarios"]["rocket_only"].get(key, "N/A")
        c = results["scenarios"]["hybrid_50pct"].get(key, "N/A")
        if isinstance(a, float):
            print(f"{key:<40} {a:<20,.2f} {b:<20,.2f} {c:<20,.2f}")
        else:
            print(f"{key:<40} {str(a):<20} {str(b):<20} {str(c):<20}")
    print("=" * 80)


def save_results(results: Dict, path: str):
    """Save results to JSON."""
    # Custom serializer for dataclass-as-dict
    class CustomEncoder(json.JSONEncoder):
        def default(self, obj):
            if hasattr(obj, '__dict__'):
                return obj.__dict__
            return super().default(obj)
    with open(path, 'w') as f:
        json.dump(results, f, indent=2, cls=CustomEncoder)
    print(f"Results saved to {path}")


# ============================================================
# 6. Verification Helpers (Minimal Gate Tests for Round 1)
# ============================================================

def verify_round1(results: Dict) -> Dict:
    """
    Minimal verification gate for Round 1 outputs.
    Checks:
    1. All three scenarios exist with numeric results
    2. Costs are positive
    3. Timelines are positive and finite
    4. Consistency: elevator only should be cheaper per ton than rocket only
    5. Consistency: hybrid cost should be between elevator-only and rocket-only
    """
    checks = []

    sc = results["scenarios"]

    # 1. Existence
    for name in ["space_elevator_only", "rocket_only", "hybrid_50pct"]:
        exists = name in sc
        checks.append({
            "name": f"{name}_exists",
            "passed": exists,
            "detail": "" if exists else f"Missing scenario: {name}"
        })

    # 2. Positive costs
    for name in ["space_elevator_only", "rocket_only", "hybrid_50pct"]:
        cost = sc[name].get("total_cost_usd", 0)
        positive = cost > 0
        checks.append({
            "name": f"{name}_cost_positive",
            "passed": positive,
            "detail": f"cost={cost:.2e}"
        })

    # 3. Positive finite timelines
    for name in ["space_elevator_only", "rocket_only", "hybrid_50pct"]:
        years = sc[name].get("total_years", 0)
        finite = 0 < years < 1e6
        checks.append({
            "name": f"{name}_timeline_finite",
            "passed": finite,
            "detail": f"years={years}"
        })

    # 4. Cost ordering: elevator < hybrid < rocket
    cost_a = sc["space_elevator_only"]["cost_per_ton"]
    cost_b = sc["rocket_only"]["cost_per_ton"]
    cost_c = sc["hybrid_50pct"]["cost_per_ton"]

    checks.append({
        "name": "cost_elevator_cheaper_than_rocket",
        "passed": cost_a < cost_b,
        "detail": f"elevator={cost_a:.2f}, rocket={cost_b:.2f}"
    })
    checks.append({
        "name": "cost_hybrid_between_elevator_and_rocket",
        "passed": cost_a <= cost_c <= cost_b,
        "detail": f"elevator={cost_a:.2f}, hybrid={cost_c:.2f}, rocket={cost_b:.2f}"
    })

    # 5. Timeline ordering: elevator < hybrid < rocket (usually)
    years_a = sc["space_elevator_only"]["total_years"]
    years_b = sc["rocket_only"]["total_years"]
    years_c = sc["hybrid_50pct"]["total_years"]

    checks.append({
        "name": "timeline_elevator_faster_than_rocket",
        "passed": years_a < years_b,
        "detail": f"elevator={years_a:.1f}, rocket={years_b:.1f}"
    })

    n_passed = sum(1 for c in checks if c["passed"])
    n_total = len(checks)

    return {
        "verification_round": 1,
        "n_passed": n_passed,
        "n_total": n_total,
        "all_passed": n_passed == n_total,
        "checks": checks,
    }


# ============================================================
# 7. Main
# ============================================================

if __name__ == "__main__":
    const = ProblemConstants()
    assumptions = Assumptions()

    results = run_baseline_comparison(const, assumptions)
    print_comparison_table(results)

    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    # Save results
    save_results(results, os.path.join(output_dir, "round_001_results.json"))

    # Run verification
    verification = verify_round1(results)
    n_pass = verification["n_passed"]
    n_total = verification["n_total"]
    print(f"\nVerification: {n_pass}/{n_total} passed")
    for c in verification["checks"]:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")

    save_results(verification, os.path.join(output_dir, "verification_round_001.json"))
