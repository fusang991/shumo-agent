"""
MCM 2026 Problem B — Round 4: NPV Discounting & Launch Site Selection

1. Net Present Value analysis across construction timelines
2. Launch site scoring and selection
3. Updated scenario comparisons with NPV-adjusted costs
"""

import sys, os, json, math
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(__file__))
from round001_baseline_model import (
    ProblemConstants, Assumptions, ScenarioResult,
    model_space_elevator_only, model_rocket_only,
    save_results
)
from round002_isru_and_sensitivity import ISRU_SCENARIOS


# ============================================================
# 1. NPV Model
# ============================================================

def npv_of_annual_costs(
    annual_costs: List[float],
    discount_rate: float,
    base_year: int = 2050,
) -> float:
    """
    Compute NPV of a series of annual costs.
    annual_costs[i] = cost in year base_year + i.
    """
    npv = 0.0
    for i, cost in enumerate(annual_costs):
        npv += cost / ((1 + discount_rate) ** i)
    return npv


def compute_npv_for_scenario(
    total_mass_tons: float,
    annual_throughput: float,
    cost_per_ton: float,
    construction_years: int,
    discount_rate: float = 0.03,
    ramp_up_years: int = 2,
) -> Dict:
    """
    Compute NPV for a construction campaign.

    Model: Annual cost = min(remaining_mass, annual_throughput) * cost_per_ton
    After ramp-up: full throughput
    """
    annual_costs = []
    remaining = total_mass_tons

    for year_idx in range(construction_years):
        # Ramp-up factor
        if year_idx < ramp_up_years:
            throughput = annual_throughput * (year_idx + 1) / ramp_up_years
        else:
            throughput = annual_throughput

        mass_this_year = min(remaining, throughput)
        if mass_this_year <= 0:
            break
        cost_this_year = mass_this_year * cost_per_ton
        annual_costs.append(cost_this_year)
        remaining -= mass_this_year

    npv = npv_of_annual_costs(annual_costs, discount_rate)
    undiscounted = sum(annual_costs)
    return {
        "total_mass_tons": total_mass_tons,
        "annual_throughput_tons": annual_throughput,
        "cost_per_ton": cost_per_ton,
        "construction_years": construction_years,
        "discount_rate": discount_rate,
        "undiscounted_total_usd": undiscounted,
        "npv_total_usd": npv,
        "npv_to_undiscounted_ratio": npv / undiscounted if undiscounted > 0 else 0,
        "annual_cost_series": annual_costs,
    }


def npv_comparison_all_scenarios(
    isru_name: str = "moderate",
    discount_rate: float = 0.03,
) -> Dict:
    """NPV comparison across all three transport scenarios."""
    isru = ISRU_SCENARIOS[isru_name]
    const = ProblemConstants()
    earth_mass = isru.earth_mass(const.total_materials)
    const.total_materials = earth_mass
    assumptions = Assumptions()

    # Scenario A: Elevator only
    se_result = model_space_elevator_only(const, assumptions)
    se_npv = compute_npv_for_scenario(
        earth_mass,
        const.total_elevator_capacity,
        assumptions.cost_per_ton_elevator * (1 + 0.20),  # incl apex rocket
        int(se_result.total_years),
        discount_rate,
    )

    # Scenario B: Rocket only
    r_result = model_rocket_only(const, assumptions)
    payload = assumptions.rocket_payload_nominal
    cost_per_launch = assumptions.cost_per_rocket_launch
    cost_per_ton_rocket = cost_per_launch / payload
    max_launches_per_year = const.n_rocket_sites * assumptions.max_launches_per_site_per_year
    rocket_annual_throughput = max_launches_per_year * payload

    r_npv = compute_npv_for_scenario(
        earth_mass,
        rocket_annual_throughput,
        cost_per_ton_rocket,
        int(r_result.total_years),
        discount_rate,
    )

    # Scenario C: Hybrid (optimal from Round 3 — 100% elevator with ISRU)
    h_result = se_result  # With ISRU, 100% elevator is optimal
    h_npv = se_npv

    return {
        "isru_scenario": isru_name,
        "discount_rate": discount_rate,
        "earth_mass_tons": earth_mass,
        "space_elevator_only": se_npv,
        "rocket_only": r_npv,
        "hybrid_optimal": h_npv,
        "comparison": {
            "elevator_npv_trillion": se_npv["npv_total_usd"] / 1e12,
            "rocket_npv_trillion": r_npv["npv_total_usd"] / 1e12,
            "elevator_undiscounted_trillion": se_npv["undiscounted_total_usd"] / 1e12,
            "rocket_undiscounted_trillion": r_npv["undiscounted_total_usd"] / 1e12,
            "npv_ratio_elevator_vs_rocket": se_npv["npv_total_usd"] / r_npv["npv_total_usd"] if r_npv["npv_total_usd"] > 0 else 0,
        }
    }


def npv_sensitivity_scan() -> Dict:
    """Scan discount rates across all ISRU scenarios."""
    rates = [0.01, 0.03, 0.05, 0.07]
    results = {}
    for rate in rates:
        rate_results = {}
        for name in ISRU_SCENARIOS:
            rate_results[name] = npv_comparison_all_scenarios(name, rate)
        results[f"rate_{rate:.0%}"] = rate_results
    return results


# ============================================================
# 2. Launch Site Selection
# ============================================================

@dataclass
class LaunchSite:
    name: str
    country: str
    latitude: float  # degrees from equator (absolute)
    infrastructure_score: float  # 1-10
    political_stability: float  # 1-10
    weather_score: float  # 1-10
    notes: str = ""

    @property
    def latitude_advantage(self) -> float:
        """Closer to equator = better (Earth rotation boost)."""
        return max(0, 1 - abs(self.latitude) / 60)  # 1.0 at equator, 0 at 60°N/S

    @property
    def composite_score(self) -> float:
        """Weighted composite for site selection."""
        w_lat = 0.30
        w_infra = 0.30
        w_stab = 0.25
        w_weather = 0.15
        return (
            w_lat * self.latitude_advantage +
            w_infra * self.infrastructure_score / 10 +
            w_stab * self.political_stability / 10 +
            w_weather * self.weather_score / 10
        )


LAUNCH_SITES = [
    LaunchSite("Alaska", "USA", 61.2, 5, 8, 4, "High latitude limits payload; Kodiak Island"),
    LaunchSite("California", "USA", 34.7, 9, 8, 7, "Vandenberg SFB; polar orbits specialized"),
    LaunchSite("Texas", "USA", 26.0, 9, 8, 6, "SpaceX Boca Chica; good latitude"),
    LaunchSite("Florida", "USA", 28.5, 10, 8, 5, "Cape Canaveral/KSC; best US site, frequent weather delays"),
    LaunchSite("Virginia", "USA", 37.8, 7, 8, 6, "Wallops Island; smaller launch capacity"),
    LaunchSite("Kazakhstan", "Kazakhstan", 45.6, 8, 5, 7, "Baikonur; established but political risk"),
    LaunchSite("French Guiana", "France/EU", 5.2, 9, 9, 6, "Kourou; near-equatorial, excellent location"),
    LaunchSite("Satish Dhawan", "India", 13.7, 7, 7, 7, "Sriharikota; good latitude, growing capability"),
    LaunchSite("Taiyuan", "China", 37.8, 8, 6, 6, "Inland site; less ideal latitude"),
    LaunchSite("Mahia Peninsula", "New Zealand", 39.3, 5, 9, 7, "Rocket Lab; remote but stable"),
]


def score_launch_sites() -> Dict:
    """Score and rank all launch sites."""
    scored = []
    for site in LAUNCH_SITES:
        scored.append({
            "name": site.name,
            "country": site.country,
            "latitude": site.latitude,
            "latitude_advantage": round(site.latitude_advantage, 3),
            "infrastructure_score": site.infrastructure_score,
            "political_stability": site.political_stability,
            "weather_score": site.weather_score,
            "composite_score": round(site.composite_score, 3),
        })

    scored.sort(key=lambda s: s["composite_score"], reverse=True)
    return {
        "sites": scored,
        "top_sites": [s["name"] for s in scored[:5]],
        "recommended_sites": [s["name"] for s in scored if s["composite_score"] >= 0.7],
    }


def optimize_launch_site_selection(
    earth_mass: float,
    payload_per_launch: float = 125,
    max_launches_per_site_per_year: int = 100,
) -> Dict:
    """
    Given launch site scores, determine optimal subset of sites to use.
    """
    scored = score_launch_sites()
    best_sites = scored["sites"]

    results = []
    for n_sites in range(1, len(best_sites) + 1):
        selected = best_sites[:n_sites]
        total_capacity = n_sites * max_launches_per_site_per_year * payload_per_launch
        years = math.ceil(earth_mass / total_capacity) if total_capacity > 0 else 1e9
        launches = math.ceil(earth_mass / payload_per_launch)
        results.append({
            "n_sites": n_sites,
            "sites": [s["name"] for s in selected],
            "total_annual_capacity": total_capacity,
            "years_needed": years + 1,  # +1 prep year
            "launches_needed": launches,
            "avg_composite_score": sum(s["composite_score"] for s in selected) / n_sites,
        })

    return {
        "earth_mass_tons": earth_mass,
        "payload_per_launch": payload_per_launch,
        "max_launches_per_site_per_year": max_launches_per_site_per_year,
        "site_selection_results": results,
        "all_sites_ranked": best_sites,
    }


# ============================================================
# 3. Main
# ============================================================

def print_npv_results(npv_results: Dict):
    """Print NPV comparison."""
    rate = npv_results["discount_rate"]
    print(f"\n=== NPV Analysis (discount rate={rate:.0%}) ===")
    print(f"ISRU: {npv_results['isru_scenario']}")
    print(f"Earth mass: {npv_results['earth_mass_tons']:.2e} t")
    print("-" * 60)

    for scenario_name in ["space_elevator_only", "rocket_only"]:
        data = npv_results[scenario_name]
        print(f"\n{scenario_name}:")
        print(f"  Undiscounted: ${data['undiscounted_total_usd']:.2e} ({data['undiscounted_total_usd']/1e12:.2f}T)")
        print(f"  NPV @ {rate:.0%}: ${data['npv_total_usd']:.2e} ({data['npv_total_usd']/1e12:.2f}T)")
        print(f"  NPV/Undiscounted ratio: {data['npv_to_undiscounted_ratio']:.3f}")
        print(f"  Construction: {data['construction_years']} years")

    comp = npv_results["comparison"]
    print(f"\nRatio (elevator NPV / rocket NPV): {comp['npv_ratio_elevator_vs_rocket']:.4f}")


def print_site_selection(site_results: Dict):
    """Print launch site selection results."""
    print("\n=== Launch Site Ranking ===")
    for s in site_results["sites"]:
        print(f"  {s['name']:<20} lat={s['latitude']:5.1f}°  composite={s['composite_score']:.3f}")

    print(f"\nRecommended sites: {', '.join(site_results['recommended_sites'])}")

    print("\nSite count optimization:")
    for r in site_results.get("site_selection_results", []):
        print(f"  {r['n_sites']} sites: {r['years_needed']} years, {r['launches_needed']:,} launches, "
              f"avg score={r['avg_composite_score']:.3f}")


if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    # 1. NPV comparison (moderate ISRU, 3% discount)
    print("=" * 60)
    print("ROUND 4: NPV Discounting & Launch Site Selection")
    print("=" * 60)

    npv_moderate = npv_comparison_all_scenarios("moderate", 0.03)
    print_npv_results(npv_moderate)
    save_results(npv_moderate, os.path.join(output_dir, "round_004_npv_moderate.json"))

    # 2. NPV sensitivity across rates
    npv_sens = npv_sensitivity_scan()
    save_results(npv_sens, os.path.join(output_dir, "round_004_npv_sensitivity.json"))

    print("\n" + "-" * 60)
    print("NPV Sensitivity (all ISRU × all rates):")
    for rate_key, rate_data in npv_sens.items():
        for isru_name, isru_data in rate_data.items():
            se_npv = isru_data["space_elevator_only"]["npv_total_usd"] / 1e12
            r_npv = isru_data["rocket_only"]["npv_total_usd"] / 1e12
            print(f"  {rate_key}, {isru_name}: SE NPV=${se_npv:.2f}T, Rocket NPV=${r_npv:.2f}T")

    # 3. Launch site selection
    site_selection = score_launch_sites()
    isru = ISRU_SCENARIOS["moderate"]
    earth_mass = isru.earth_mass(100e6)
    site_opt = optimize_launch_site_selection(earth_mass)
    site_opt["site_scoring"] = site_selection
    print_site_selection(site_selection)
    print_site_selection(site_opt["site_scoring"])  # nested inside site_opt
    save_results(site_opt, os.path.join(output_dir, "round_004_launch_sites.json"))

    # 4. Verification
    checks = []

    # NPV < undiscounted
    for sc in ["space_elevator_only", "rocket_only"]:
        d = npv_moderate[sc]
        checks.append({
            "name": f"npv_less_than_undiscounted_{sc}",
            "passed": d["npv_total_usd"] < d["undiscounted_total_usd"],
            "detail": f"NPV={d['npv_total_usd']:.2e}, undiscounted={d['undiscounted_total_usd']:.2e}"
        })

    # Higher discount rate => lower NPV
    for isru_name in ["moderate", "aggressive"]:
        npvs = []
        for rate_key, rate_data in npv_sens.items():
            npvs.append(rate_data[isru_name]["space_elevator_only"]["npv_total_usd"])
        monotonic = all(npvs[i] >= npvs[i+1] for i in range(len(npvs)-1))
        checks.append({
            "name": f"npv_monotonic_with_rate_{isru_name}",
            "passed": monotonic,
            "detail": f"NPVs={npvs}"
        })

    # Launch site: at least 3 sites should score >= 0.7
    n_good = sum(1 for s in site_selection["sites"] if s["composite_score"] >= 0.7)
    checks.append({
        "name": "at_least_3_good_launch_sites",
        "passed": n_good >= 3,
        "detail": f"{n_good} sites with score >= 0.7"
    })

    # French Guiana should be top-3 (near equatorial)
    fg_rank = next(i+1 for i, s in enumerate(site_selection["sites"]) if s["name"] == "French Guiana")
    checks.append({
        "name": "french_guiana_in_top3",
        "passed": fg_rank <= 3,
        "detail": f"French Guiana rank: {fg_rank}"
    })

    n_passed = sum(1 for c in checks if c["passed"])
    verification = {
        "verification_round": 4,
        "n_passed": n_passed,
        "n_total": len(checks),
        "all_passed": n_passed == len(checks),
        "checks": checks,
    }
    print(f"\nVerification: {n_passed}/{len(checks)} passed")
    for c in checks:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")
    save_results(verification, os.path.join(output_dir, "verification_round_004.json"))
