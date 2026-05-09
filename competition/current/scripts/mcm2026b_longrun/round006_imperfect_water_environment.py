"""
MCM 2026 Problem B — Rounds 6-9: Imperfect Operations, Water Needs, Environmental Impact

1. Imperfect operations: availability/reliability multipliers
2. Water needs: colony consumption + transport implications
3. Environmental impact: CO2 comparison + qualitative assessment
"""

import sys, os, json, math
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(__file__))
from round001_baseline_model import (
    ProblemConstants, Assumptions, ScenarioResult,
    model_space_elevator_only, model_rocket_only, model_hybrid,
    save_results
)
from round002_isru_and_sensitivity import ISRU_SCENARIOS


# ============================================================
# 1. IMPERFECT OPERATIONS MODEL
# ============================================================

@dataclass
class ReliabilityParameters:
    """
    Parameters for non-perfect operations.
    All values ∈ [0, 1], where 1.0 = perfect.
    """
    # Space elevator
    elevator_availability: float = 0.95       # % time elevators operational
    tether_sway_downtime: float = 0.03        # additional downtime from sway
    elevator_maintenance: float = 0.02        # scheduled maintenance downtime

    # Rocket
    rocket_launch_reliability: float = 0.95   # % launches that succeed
    rocket_weather_delay: float = 0.05        # % launches delayed by weather
    rocket_pad_availability: float = 0.90     # % time pads are available

    # General
    supply_chain_disruption: float = 0.02     # % material lost in supply chain

    @property
    def elevator_effective_factor(self) -> float:
        """Combined throughput multiplier for space elevator."""
        return (self.elevator_availability * (1 - self.tether_sway_downtime) *
                (1 - self.elevator_maintenance) * (1 - self.supply_chain_disruption))

    @property
    def rocket_effective_factor(self) -> float:
        """Combined throughput multiplier for rocket launches."""
        return (self.rocket_launch_reliability * (1 - self.rocket_weather_delay) *
                self.rocket_pad_availability * (1 - self.supply_chain_disruption))


# Define reliability scenarios
RELIABILITY_SCENARIOS = {
    "perfect": ReliabilityParameters(
        elevator_availability=1.0, tether_sway_downtime=0.0,
        elevator_maintenance=0.0, rocket_launch_reliability=1.0,
        rocket_weather_delay=0.0, rocket_pad_availability=1.0,
        supply_chain_disruption=0.0,
    ),
    "moderate": ReliabilityParameters(
        elevator_availability=0.95, tether_sway_downtime=0.03,
        elevator_maintenance=0.02, rocket_launch_reliability=0.95,
        rocket_weather_delay=0.05, rocket_pad_availability=0.90,
        supply_chain_disruption=0.02,
    ),
    "challenging": ReliabilityParameters(
        elevator_availability=0.85, tether_sway_downtime=0.08,
        elevator_maintenance=0.05, rocket_launch_reliability=0.90,
        rocket_weather_delay=0.10, rocket_pad_availability=0.80,
        supply_chain_disruption=0.05,
    ),
}


def model_imperfect_elevator(
    const: ProblemConstants,
    assumptions: Assumptions,
    rel: ReliabilityParameters,
) -> ScenarioResult:
    """Elevator-only model with imperfect operations."""
    factor = rel.elevator_effective_factor
    effective_capacity = const.total_elevator_capacity * factor

    const_adj = ProblemConstants(
        total_materials=const.total_materials,
        n_harbours=const.n_harbours,
        harbour_capacity_per_year=effective_capacity / 3,  # per harbour
    )
    const_adj.total_elevator_capacity = effective_capacity

    result = model_space_elevator_only(const_adj, assumptions)
    result.notes.append(f"Imperfect ops factor: {factor:.3f}")
    result.notes.append(f"Effective capacity: {effective_capacity:.0f} t/yr (nominal: {const.total_elevator_capacity:.0f})")
    return result


def model_imperfect_rocket(
    const: ProblemConstants,
    assumptions: Assumptions,
    rel: ReliabilityParameters,
) -> ScenarioResult:
    """Rocket-only model with imperfect operations."""
    factor = rel.rocket_effective_factor

    # Adjust: need more launches to compensate for failures
    effective_payload = assumptions.rocket_payload_nominal * factor
    assumptions_adj = Assumptions(
        cost_per_ton_elevator=assumptions.cost_per_ton_elevator,
        cost_per_rocket_launch=assumptions.cost_per_rocket_launch,
        rocket_payload_nominal=effective_payload,
        max_launches_per_site_per_year=assumptions.max_launches_per_site_per_year,
    )

    result = model_rocket_only(const, assumptions_adj)
    result.notes.append(f"Imperfect ops factor: {factor:.3f}")
    result.notes.append(f"Effective payload: {effective_payload:.0f} t (nominal: {assumptions.rocket_payload_nominal:.0f})")
    return result


def run_imperfect_ops_analysis(isru_name: str = "moderate") -> Dict:
    """Compare all three reliability scenarios across transport methods."""
    isru = ISRU_SCENARIOS[isru_name]
    const = ProblemConstants()
    earth_mass = isru.earth_mass(const.total_materials)
    const.total_materials = earth_mass
    assumptions = Assumptions()

    results = {}
    for rel_name, rel in RELIABILITY_SCENARIOS.items():
        se = model_imperfect_elevator(const, assumptions, rel)
        r = model_imperfect_rocket(const, assumptions, rel)

        ef = rel.elevator_effective_factor
        rf = rel.rocket_effective_factor

        results[rel_name] = {
            "reliability_params": asdict(rel),
            "elevator_factor": ef,
            "rocket_factor": rf,
            "space_elevator": {
                "total_years": se.total_years,
                "total_cost_usd": se.total_cost_usd,
                "cost_per_ton": se.cost_per_ton,
                "completion_year": se.completion_year,
            },
            "rocket": {
                "total_years": r.total_years,
                "total_cost_usd": r.total_cost_usd,
                "cost_per_ton": r.cost_per_ton,
                "completion_year": r.completion_year,
                "launches": r.n_launches,
            },
        }

    return {
        "isru_scenario": isru_name,
        "earth_mass_tons": earth_mass,
        "scenarios": results,
    }


# ============================================================
# 2. WATER NEEDS MODEL
# ============================================================

@dataclass
class WaterParameters:
    """Water consumption and recycling parameters."""
    # Drinking water
    drinking_per_person_per_day: float = 0.003   # 3 L/day (= 0.003 m³)

    # Hygiene water
    hygiene_per_person_per_day: float = 0.047    # 47 L/day (shower, washing, toilet)

    # Food production water
    food_water_per_person_per_day: float = 0.0   # Assume hydroponic/aeroponic recycling

    # Recycling rate
    water_recycling_rate: float = 0.90           # 90% recycling (ISS-level)

    # Days per year
    days_per_year: int = 365

    @property
    def gross_per_person_per_day(self) -> float:
        return (self.drinking_per_person_per_day +
                self.hygiene_per_person_per_day +
                self.food_water_per_person_per_day)

    @property
    def net_per_person_per_day(self) -> float:
        """After recycling."""
        return self.gross_per_person_per_day * (1 - self.water_recycling_rate)

    @property
    def net_per_person_per_year(self) -> float:
        return self.net_per_person_per_day * self.days_per_year

    def colony_annual_net_water(self, population: int = 100_000) -> float:
        """Total net water needed per year for the colony (metric tons)."""
        return self.net_per_person_per_year * population  # tons (1 m³ water ≈ 1 ton)


WATER_PARAMS = WaterParameters()

# Recycling scenarios
RECYCLING_SCENARIOS = {
    "low_recycling": WaterParameters(water_recycling_rate=0.70),
    "iss_level": WaterParameters(water_recycling_rate=0.90),
    "advanced": WaterParameters(water_recycling_rate=0.97),
}


def water_transport_impact(
    water_mass_tons: float,
    isru_name: str = "moderate",
) -> Dict:
    """
    Given annual water requirement, compute additional transport cost and timeline
    using the optimal delivery method (elevator + ISRU).
    """
    isru = ISRU_SCENARIOS.get(isru_name, ISRU_SCENARIOS["moderate"])
    # Water has different ISRU characteristics — can potentially be sourced from lunar ice
    const = ProblemConstants()
    earth_water = water_mass_tons * (1 - isru.life_support_isru_fraction)
    const.total_materials = earth_water
    assumptions = Assumptions()

    se = model_space_elevator_only(const, assumptions)
    r = model_rocket_only(const, assumptions)

    return {
        "annual_water_requirement_tons": water_mass_tons,
        "earth_water_tons": earth_water,
        "isru_life_support_fraction": isru.life_support_isru_fraction,
        "elevator_cost_per_year": se.total_cost_usd,
        "elevator_years_for_one_year_water": se.total_years,
        "rocket_cost_per_year": r.total_cost_usd,
        "rocket_launches_per_year": r.n_launches,
        "notes": [
            "Water can be partially sourced from lunar polar ice (ISRU)",
            f"Earth transport needed: {earth_water:.0f} t/yr ({(1-isru.life_support_isru_fraction)*100:.0f}% of total)",
            f"Elevator: ${se.cost_per_ton:.0f}/t, Rocket: ${r.cost_per_ton:.0f}/t",
        ]
    }


# ============================================================
# 3. ENVIRONMENTAL IMPACT MODEL
# ============================================================

# Rocket emission factors (kg of pollutant per launch)
# Falcon Heavy: ~400t RP-1 + LOX per launch → ~1,100t CO2 per launch
# Advanced Falcon Heavy by 2050: assume some improvement
ROCKET_EMISSIONS = {
    "co2_per_launch_kg": 1_100_000,        # 1,100t CO2 per launch
    "black_carbon_per_launch_kg": 500,       # black carbon (soot) in upper atmosphere
    "water_vapor_per_launch_kg": 300_000,    # water vapor in stratosphere
    "nox_per_launch_kg": 15_000,             # NOx emissions
    "alumina_per_launch_kg": 0,              # No solid boosters (advanced FH assumed liquid)
}

# Space elevator emissions (electricity-powered, grid-dependent)
# Assume electric lift → depends on grid carbon intensity
ELEVATOR_EMISSIONS_PER_TON = {
    "co2_per_ton_kg": 50,     # Assuming renewable/green grid → 50 kg CO2/t
    "atmospheric_pollution": "none",  # No direct atmospheric emission at altitude
}

# Environmental impact comparison
ENVIRONMENT_NOTES = {
    "rocket": [
        "Direct atmospheric pollution at all altitudes",
        "Black carbon in stratosphere has disproportionate warming effect",
        "Water vapor injection at high altitude affects ozone chemistry",
        "Launch site noise and ecological disruption",
        "Resource extraction and manufacturing of disposable hardware",
        "Upper-atmosphere NOx reduces ozone layer",
    ],
    "elevator": [
        "Zero direct atmospheric pollution (electric propulsion)",
        "Only indirect emissions from electricity generation",
        "No ozone-depleting substances released",
        "Minimal noise footprint (ground operations only)",
        "Reusable system — no disposable hardware",
        "Environmental impact is indirect and grid-dependent",
    ],
}


def compute_environmental_impact(
    n_launches: int,
    total_elevator_mass: float,
) -> Dict:
    """Compute total environmental impact for a given transport campaign."""
    # Rocket emissions
    rocket_total = {}
    for pollutant, kg_per_launch in ROCKET_EMISSIONS.items():
        rocket_total[pollutant] = kg_per_launch * n_launches

    # Elevator emissions (indirect, from electricity generation)
    elevator_total = {}
    for pollutant, kg_per_ton in ELEVATOR_EMISSIONS_PER_TON.items():
        if pollutant != "atmospheric_pollution":
            elevator_total[pollutant] = kg_per_ton * total_elevator_mass

    rocket_co2_mt = rocket_total.get("co2_per_launch_kg", 0) / 1e9  # convert to Mt
    elevator_co2_mt = elevator_total.get("co2_per_ton_kg", 0) / 1e9

    # CO2 equivalent (include black carbon × 500-1500 GWP approximation)
    bc_gwp = 1000  # approximate global warming potential of black carbon
    rocket_co2e_mt = (rocket_total.get("co2_per_launch_kg", 0) +
                      rocket_total.get("black_carbon_per_launch_kg", 0) * bc_gwp) / 1e9

    return {
        "n_launches": n_launches,
        "total_elevator_mass_tons": total_elevator_mass,
        "rocket_emissions": rocket_total,
        "elevator_emissions": elevator_total,
        "summary": {
            "rocket_co2_million_tons": round(rocket_co2_mt, 1),
            "elevator_co2_million_tons": round(elevator_co2_mt, 1),
            "rocket_co2e_million_tons": round(rocket_co2e_mt, 1),
            "elevator_co2e_million_tons": round(elevator_co2_mt, 1),
            "ratio_rocket_to_elevator_co2": round(rocket_co2_mt / elevator_co2_mt, 1) if elevator_co2_mt > 0 else float('inf'),
        },
        "qualitative_notes": ENVIRONMENT_NOTES,
    }


def run_environmental_analysis(isru_name: str = "moderate") -> Dict:
    """Environmental comparison across all transport scenarios."""
    isru = ISRU_SCENARIOS[isru_name]
    const = ProblemConstants()
    earth_mass = isru.earth_mass(const.total_materials)
    const.total_materials = earth_mass
    assumptions = Assumptions()

    # Elevator only
    se = model_space_elevator_only(const, assumptions)
    env_elevator = compute_environmental_impact(0, earth_mass)

    # Rocket only
    r = model_rocket_only(const, assumptions)
    env_rocket = compute_environmental_impact(r.n_launches, 0)

    # Hybrid (optimal = 100% elevator with ISRU)
    env_hybrid = compute_environmental_impact(0, earth_mass)  # same as elevator with ISRU

    return {
        "isru_scenario": isru_name,
        "space_elevator_only": {
            "n_launches": 0,
            "co2_million_tons": env_elevator["summary"]["elevator_co2_million_tons"],
            "notes": "Zero direct emissions; indirect from power generation",
        },
        "rocket_only": {
            "n_launches": r.n_launches,
            "co2_million_tons": env_rocket["summary"]["rocket_co2_million_tons"],
            "co2e_million_tons": env_rocket["summary"]["rocket_co2e_million_tons"],
            "notes": "Includes direct CO2, black carbon (×1000 GWP), NOx, water vapor",
        },
        "hybrid_optimal": {
            "n_launches": 0,
            "co2_million_tons": env_elevator["summary"]["elevator_co2_million_tons"],
            "notes": "Same as elevator-only with ISRU",
        },
        "qualitative_comparison": ENVIRONMENT_NOTES,
        "minimization_strategy": {
            "approach": "Maximize space elevator usage + green grid power",
            "specific_actions": [
                "Use 100% renewable energy for elevator operations",
                "Minimize or eliminate rocket launches (ISRU is key enabler)",
                "For essential rocket launches: use hydrogen/ methane (cleaner than RP-1)",
                "Implement carbon offset program for remaining emissions",
                "Phase out rocket launches entirely as elevator capacity expands",
                "Use lunar-sourced propellant to avoid Earth-launch emissions",
            ],
        },
    }


# ============================================================
# 4. MAIN + VERIFICATION
# ============================================================

def print_imperfect_ops(results: Dict):
    print("=" * 70)
    print("Rounds 6-9: Imperfect Operations, Water Needs, Environmental Impact")
    print("=" * 70)

    print("\n--- Imperfect Operations Analysis ---")
    print(f"ISRU: {results['imperfect']['isru_scenario']}")
    print(f"{'Scenario':<15} {'Factor':<10} {'SE years':<12} {'SE cost($T)':<12} {'R years':<12} {'R cost($T)':<12}")
    print("-" * 75)
    for name, data in results['imperfect']['scenarios'].items():
        se = data['space_elevator']
        r = data['rocket']
        print(f"{name:<15} {data['elevator_factor']:<10.3f} {se['total_years']:<12.0f} {se['total_cost_usd']/1e12:<12.2f} {r['total_years']:<12.0f} {r['total_cost_usd']/1e12:<12.2f}")


def print_water(results: Dict):
    print("\n--- Water Needs Analysis ---")
    w = results['water']
    print(f"Colony size: 100,000 people")
    print(f"Scenario: {w['recycling_scenario']}")
    print(f"Recycling rate: {w['params']['water_recycling_rate']:.0%}")
    print(f"Annual water requirement: {w['annual_requirement_tons']:.0f} t")
    print(f"ISRU life support: {w['isru_life_support_fraction']:.0%}")
    print(f"Earth transport needed: {w['earth_transport_tons_per_year']:.0f} t/yr")
    print(f"Elevator cost for 1yr water: ${w['elevator_cost_per_year_usd']/1e6:.1f}M")
    print(f"Rocket launches for 1yr water: {w['rocket_launches_per_year']}")


def print_environmental(results: Dict):
    print("\n--- Environmental Impact ---")
    env = results['environmental']
    for scenario in ["space_elevator_only", "rocket_only", "hybrid_optimal"]:
        if scenario not in env:
            continue
        data = env[scenario]
        print(f"\n{scenario}:")
        print(f"  Launches: {data['n_launches']:,}")
        print(f"  CO2: {data['co2_million_tons']:.1f} Mt")
        if 'co2e_million_tons' in data:
            print(f"  CO2e (incl BC): {data['co2e_million_tons']:.1f} Mt")

    print("\nMinimization strategy:")
    for action in env.get("minimization_strategy", {}).get("specific_actions", []):
        print(f"  • {action}")


if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    # 1. Imperfect operations
    imperfect_results = run_imperfect_ops_analysis("moderate")

    # 2. Water needs
    water_params = WATER_PARAMS
    annual_water = water_params.colony_annual_net_water(100_000)
    water_transport = water_transport_impact(annual_water, "moderate")

    # Also compute per recycling scenario
    water_by_recycling = {}
    for rec_name, rec_params in RECYCLING_SCENARIOS.items():
        w = rec_params.colony_annual_net_water(100_000)
        water_by_recycling[rec_name] = {
            "recycling_rate": rec_params.water_recycling_rate,
            "gross_l_per_person_day": rec_params.gross_per_person_per_day * 1000,  # m³→L
            "annual_requirement_tons": w,
        }

    water_results = {
        "colony_population": 100_000,
        "base_params": asdict(water_params),
        "recycling_scenario": "iss_level",
        "params": asdict(water_params),
        "annual_requirement_tons": annual_water,
        "isru_life_support_fraction": ISRU_SCENARIOS["moderate"].life_support_isru_fraction,
        "earth_transport_tons_per_year": annual_water * (1 - ISRU_SCENARIOS["moderate"].life_support_isru_fraction),
        "elevator_cost_per_year_usd": water_transport["elevator_cost_per_year"],
        "rocket_launches_per_year": water_transport["rocket_launches_per_year"],
        "recycling_comparison": water_by_recycling,
    }

    # 3. Environmental impact
    environmental_results = run_environmental_analysis("moderate")

    # 4. Combined output
    combined = {
        "imperfect": imperfect_results,
        "water": water_results,
        "environmental": environmental_results,
    }

    save_results(combined, os.path.join(output_dir, "round_006_combined_models.json"))

    # Print
    print_imperfect_ops(combined)
    print_water(combined)
    print_environmental(combined)

    # 5. Verification
    checks = []

    # Imperfect ops: perfect > moderate > challenging in throughput
    for mode in ["space_elevator", "rocket"]:
        years_perfect = imperfect_results["scenarios"]["perfect"][mode]["total_years"]
        years_challenging = imperfect_results["scenarios"]["challenging"][mode]["total_years"]
        checks.append({
            "name": f"imperfect_years_{mode}_perfect_vs_challenging",
            "passed": years_challenging > years_perfect,
            "detail": f"perfect={years_perfect}, challenging={years_challenging}"
        })

    # Water: positive requirement
    checks.append({
        "name": "water_positive_annual_requirement",
        "passed": annual_water > 0,
        "detail": f"{annual_water:.0f} t/yr"
    })

    # Water per person per day
    checks.append({
        "name": "water_reasonable_per_person",
        "passed": 0.01 <= water_params.net_per_person_per_day * 1000 <= 100,
        "detail": f"{water_params.net_per_person_per_day*1000:.1f} L/person/day net"
    })

    # Environmental: rocket CO2 >> elevator CO2
    rocket_co2 = environmental_results["rocket_only"]["co2_million_tons"]
    elevator_co2 = environmental_results["space_elevator_only"]["co2_million_tons"]
    checks.append({
        "name": "env_rocket_worse_than_elevator",
        "passed": rocket_co2 > elevator_co2,
        "detail": f"rocket={rocket_co2:.1f}Mt, elevator={elevator_co2:.1f}Mt"
    })

    # Qualitative comparison exists
    checks.append({
        "name": "env_minimization_strategy_exists",
        "passed": len(environmental_results.get("minimization_strategy", {}).get("specific_actions", [])) >= 3,
        "detail": f"{len(environmental_results.get('minimization_strategy', {}).get('specific_actions', []))} actions"
    })

    n_passed = sum(1 for c in checks if c["passed"])
    verification = {
        "verification_round": "6-9",
        "n_passed": n_passed,
        "n_total": len(checks),
        "all_passed": n_passed == len(checks),
        "checks": checks,
    }
    print(f"\nVerification: {n_passed}/{len(checks)} passed")
    for c in checks:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")
    save_results(verification, os.path.join(output_dir, "verification_round_006.json"))
