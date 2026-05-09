"""
MCM 2026 Problem B — Round 11: Launch Site Physics-Based Optimization

Refines Round 4 launch site model with:
1. Physics-based payload boost from Earth's rotation
2. Site-specific annual capacity constraints
3. Geographic reliability through distributed selection
4. Launch campaign scheduling optimization
5. Cross-referenced results for paper tables
"""

import sys, os, json, math
from dataclasses import dataclass, asdict
from typing import Dict, List, Tuple, Optional
from itertools import combinations

sys.path.insert(0, os.path.dirname(__file__))
from round001_baseline_model import (
    ProblemConstants, Assumptions, ScenarioResult,
    model_rocket_only, save_results
)
from round002_isru_and_sensitivity import ISRU_SCENARIOS
from round004_npv_and_sites import LAUNCH_SITES


# ============================================================
# 1. Physics-Based Payload Model
# ============================================================

# Earth rotation velocity at equator: 1670 km/h ≈ 465 m/s
EARTH_ROTATION_VELOCITY_EQUATOR_M_S = 465.0  # m/s

# Delta-v from Earth surface to Moon (direct injection): ~12.3 km/s
DELTA_V_EARTH_TO_MOON_M_S = 12300.0


def payload_boost_from_latitude(latitude_deg: float) -> float:
    """
    Compute payload boost factor from Earth's rotation.
    At equator, the full 465 m/s rotation is available as free delta-v.
    At latitude L, rotation velocity = 465 * cos(L) m/s.

    Payload benefit: rocket equation with delta-v saving.
    Approximate benefit as: extra_payload_frac = (v_rotation / v_exhaust) * cos(L)

    For typical upper stage Isp ~450s, v_exhaust ≈ 4410 m/s.
    """
    v_exhaust = 4410.0  # m/s (typical upper stage)

    # Full rotation benefit at equator
    v_rotation_at_lat = EARTH_ROTATION_VELOCITY_EQUATOR_M_S * math.cos(math.radians(latitude_deg))

    # Payload fraction increase via rocket equation
    # The rotation doesn't reduce total delta-v much, but it helps
    # More accurate: payload increase ~ proportional to saved delta-v
    boost_frac = v_rotation_at_lat / v_exhaust
    return boost_frac


@dataclass
class SiteLaunchCapacity:
    """
    Individual launch site capabilities.
    """
    name: str
    country: str
    latitude: float           # degrees
    longitude: float          # degrees
    base_payload_tons: float  # nominal payload at this latitude

    # Capacity constraints
    max_launches_per_year: int      # max launch cadence
    pad_count: int                  # number of launch pads
    pad_reuse_days: float           # days between launches from same pad

    # Infrastructure factors
    infrastructure_score: float     # 1-10
    weather_reliability: float      # 0-1 fraction of good launch days
    political_risk: float           # 0-1 (0 = stable)

    @property
    def effective_annual_capacity(self) -> float:
        """Effective annual payload capacity (tons/year) for this site."""
        effective_launches = self.max_launches_per_year * self.weather_reliability
        return effective_launches * self.base_payload_tons * (1 + self.payload_boost)

    @property
    def payload_boost(self) -> float:
        """Fractional payload boost from Earth rotation."""
        return payload_boost_from_latitude(self.latitude)

    @property
    def net_payload_tons(self) -> float:
        """Actual payload per launch including rotation boost."""
        return self.base_payload_tons * (1 + self.payload_boost)

    @property
    def composite_reliability(self) -> float:
        """Composite reliability score for site selection."""
        return (0.4 * self.weather_reliability +
                0.3 * (self.infrastructure_score / 10) +
                0.3 * (1 - self.political_risk))


# Define all 10 launch sites with 2050-estimated capabilities
LAUNCH_SITES_2050 = [
    SiteLaunchCapacity(
        name="Alaska", country="USA", latitude=61.2, longitude=-147.5,
        base_payload_tons=125.0, max_launches_per_year=40, pad_count=2,
        pad_reuse_days=14, infrastructure_score=5, weather_reliability=0.60,
        political_risk=0.05,
    ),
    SiteLaunchCapacity(
        name="California", country="USA", latitude=34.7, longitude=-120.6,
        base_payload_tons=125.0, max_launches_per_year=60, pad_count=3,
        pad_reuse_days=10, infrastructure_score=9, weather_reliability=0.75,
        political_risk=0.05,
    ),
    SiteLaunchCapacity(
        name="Texas", country="USA", latitude=26.0, longitude=-97.2,
        base_payload_tons=125.0, max_launches_per_year=100, pad_count=4,
        pad_reuse_days=7, infrastructure_score=9, weather_reliability=0.70,
        political_risk=0.05,
    ),
    SiteLaunchCapacity(
        name="Florida", country="USA", latitude=28.5, longitude=-80.5,
        base_payload_tons=125.0, max_launches_per_year=120, pad_count=5,
        pad_reuse_days=7, infrastructure_score=10, weather_reliability=0.65,
        political_risk=0.05,
    ),
    SiteLaunchCapacity(
        name="Virginia", country="USA", latitude=37.8, longitude=-75.5,
        base_payload_tons=125.0, max_launches_per_year=30, pad_count=2,
        pad_reuse_days=14, infrastructure_score=7, weather_reliability=0.70,
        political_risk=0.05,
    ),
    SiteLaunchCapacity(
        name="Kazakhstan", country="Kazakhstan", latitude=45.6, longitude=63.4,
        base_payload_tons=125.0, max_launches_per_year=50, pad_count=4,
        pad_reuse_days=10, infrastructure_score=8, weather_reliability=0.75,
        political_risk=0.20,
    ),
    SiteLaunchCapacity(
        name="French Guiana", country="France/EU", latitude=5.2, longitude=-52.8,
        base_payload_tons=125.0, max_launches_per_year=40, pad_count=3,
        pad_reuse_days=10, infrastructure_score=9, weather_reliability=0.65,
        political_risk=0.10,
    ),
    SiteLaunchCapacity(
        name="Satish Dhawan", country="India", latitude=13.7, longitude=80.2,
        base_payload_tons=125.0, max_launches_per_year=30, pad_count=2,
        pad_reuse_days=14, infrastructure_score=7, weather_reliability=0.75,
        political_risk=0.15,
    ),
    SiteLaunchCapacity(
        name="Taiyuan", country="China", latitude=37.8, longitude=112.6,
        base_payload_tons=125.0, max_launches_per_year=40, pad_count=2,
        pad_reuse_days=14, infrastructure_score=8, weather_reliability=0.70,
        political_risk=0.15,
    ),
    SiteLaunchCapacity(
        name="Mahia Peninsula", country="New Zealand", latitude=39.3, longitude=177.9,
        base_payload_tons=125.0, max_launches_per_year=20, pad_count=1,
        pad_reuse_days=14, infrastructure_score=5, weather_reliability=0.75,
        political_risk=0.05,
    ),
]


def compute_site_physics_table() -> List[Dict]:
    """Compute physics-based payload boost for each site."""
    results = []
    for site in LAUNCH_SITES_2050:
        results.append({
            "name": site.name,
            "country": site.country,
            "latitude": site.latitude,
            "base_payload_tons": site.base_payload_tons,
            "payload_boost_factor": round(site.payload_boost, 4),
            "net_payload_tons": round(site.net_payload_tons, 1),
            "max_launches_per_year": site.max_launches_per_year,
            "pad_count": site.pad_count,
            "weather_reliability": site.weather_reliability,
            "effective_annual_capacity_tons": round(site.effective_annual_capacity, 0),
            "composite_reliability": round(site.composite_reliability, 3),
        })

    # Sort by effective capacity descending
    results.sort(key=lambda s: s["effective_annual_capacity_tons"], reverse=True)
    return results


# ============================================================
# 2. Launch Campaign Optimization
# ============================================================

@dataclass
class CampaignConfig:
    """Configuration for a rocket launch campaign."""
    site_subset: List[str]           # which sites to use
    earth_mass_tons: float           # total mass to launch
    cost_per_launch: float = 250e6   # USD/launch
    prep_years: float = 1.0

    @property
    def sites(self) -> List[SiteLaunchCapacity]:
        return [s for s in LAUNCH_SITES_2050 if s.name in self.site_subset]


def optimize_campaign_duration(
    sites: List[SiteLaunchCapacity],
    earth_mass_tons: float,
    cost_per_launch: float = 250e6,
) -> Dict:
    """
    Optimize launch campaign: allocate mass across sites based on each site's
    effective capacity, compute total duration and cost.

    Returns campaign plan with per-site breakdown.
    """
    total_annual_capacity = sum(s.effective_annual_capacity for s in sites)
    if total_annual_capacity <= 0:
        return {"feasible": False, "reason": "Zero total capacity"}

    years_needed = math.ceil(earth_mass_tons / total_annual_capacity)

    # Per-site allocation
    per_site = []
    total_launches = 0
    for site in sites:
        site_share = years_needed * site.effective_annual_capacity
        mass_from_site = min(site_share, earth_mass_tons)
        n_launches = math.ceil(mass_from_site / site.net_payload_tons)
        cost = n_launches * cost_per_launch

        per_site.append({
            "name": site.name,
            "payload_tons_per_launch": round(site.net_payload_tons, 1),
            "annual_capacity_tons": round(site.effective_annual_capacity, 0),
            "mass_allocated_tons": round(mass_from_site, 0),
            "launches": n_launches,
            "cost_usd": cost,
            "avg_launch_cadence_per_year": round(n_launches / years_needed, 1) if years_needed > 0 else 0,
        })
        total_launches += n_launches

    total_cost = total_launches * cost_per_launch
    total_years = years_needed + 1  # +1 prep year

    return {
        "feasible": True,
        "earth_mass_tons": earth_mass_tons,
        "sites_used": len(sites),
        "site_names": [s.name for s in sites],
        "total_annual_capacity_tons": round(total_annual_capacity, 0),
        "total_launches": total_launches,
        "campaign_years": total_years,
        "completion_year": 2050 + int(total_years),
        "total_cost_usd": total_cost,
        "cost_per_ton_usd": round(total_cost / earth_mass_tons, 0) if earth_mass_tons > 0 else 0,
        "per_site_breakdown": per_site,
    }


def site_selection_sweep(
    earth_mass_tons: float,
    max_sites: int = 10,
    cost_per_launch: float = 250e6,
) -> Dict:
    """
    Sweep through all possible site subsets (by score ranking),
    find optimal number of sites for given mass.
    """
    # Sort sites by composite reliability
    ranked_sites = sorted(LAUNCH_SITES_2050, key=lambda s: s.composite_reliability, reverse=True)

    results = []
    for n in range(1, max_sites + 1):
        selected = ranked_sites[:n]
        campaign = optimize_campaign_duration(selected, earth_mass_tons, cost_per_launch)
        if campaign["feasible"]:
            # Average latitude of selected sites
            avg_lat = sum(s.latitude for s in selected) / n
            results.append({
                "n_sites": n,
                "site_names": [s.name for s in selected],
                "avg_latitude": round(avg_lat, 1),
                "avg_payload_boost": round(sum(s.payload_boost for s in selected) / n, 4),
                "total_annual_capacity_tons": campaign["total_annual_capacity_tons"],
                "total_launches": campaign["total_launches"],
                "campaign_years": campaign["campaign_years"],
                "completion_year": campaign["completion_year"],
                "total_cost_usd": campaign["total_cost_usd"],
                "cost_per_ton_usd": campaign["cost_per_ton_usd"],
            })

    return {
        "earth_mass_tons": earth_mass_tons,
        "cost_per_launch": cost_per_launch,
        "site_ranking": [s.name for s in ranked_sites],
        "sweep_results": results,
    }


def find_optimal_site_subset(
    earth_mass_tons: float,
    max_sites_to_evaluate: int = 5,
    cost_per_launch: float = 250e6,
) -> Dict:
    """
    Find the optimal subset of sites by evaluating all combinations
    of up to max_sites_to_evaluate sites.
    """
    best_by_political_risk = {"low": None, "medium": None, "any": None}
    best_combination = None
    best_years = float('inf')
    best_cost = float('inf')

    all_sites = LAUNCH_SITES_2050

    for n in range(1, min(max_sites_to_evaluate, len(all_sites)) + 1):
        for combo in combinations(all_sites, n):
            campaign = optimize_campaign_duration(
                list(combo), earth_mass_tons, cost_per_launch
            )
            if not campaign["feasible"]:
                continue

            # Check political risk categories
            avg_political_risk = sum(s.political_risk for s in combo) / n

            # Overall best by timeline
            if campaign["campaign_years"] < best_years:
                best_years = campaign["campaign_years"]
                best_combination = combo
                best_cost = campaign["total_cost_usd"]

            # Best with low political risk (avg < 0.10)
            if avg_political_risk < 0.10:
                if (best_by_political_risk["low"] is None or
                    campaign["campaign_years"] < best_by_political_risk["low"]["campaign_years"]):
                    best_by_political_risk["low"] = {
                        "sites": [s.name for s in combo],
                        "campaign_years": campaign["campaign_years"],
                        "total_cost_usd": campaign["total_cost_usd"],
                        "avg_political_risk": round(avg_political_risk, 3),
                    }

    return {
        "earth_mass_tons": earth_mass_tons,
        "overall_best": {
            "sites": [s.name for s in best_combination] if best_combination else [],
            "n_sites": len(best_combination) if best_combination else 0,
            "campaign_years": best_years if best_years < float('inf') else None,
            "total_cost_usd": best_cost if best_cost < float('inf') else None,
        },
        "best_low_political_risk": best_by_political_risk["low"],
    }


# ============================================================
# 3. Comparison Across ISRU Scenarios
# ============================================================

def compare_launch_strategies_by_isru() -> Dict:
    """
    Compare optimal launch site selection across all ISRU scenarios.
    """
    comparisons = {}
    for isru_name, isru in ISRU_SCENARIOS.items():
        earth_mass = isru.earth_mass(100e6)

        # Sweep all sites
        sweep = site_selection_sweep(earth_mass)

        # Find optimal subset (up to 5 sites)
        optimal = find_optimal_site_subset(earth_mass, max_sites_to_evaluate=5)

        # Full 10-site baseline for reference
        full_campaign = optimize_campaign_duration(LAUNCH_SITES_2050, earth_mass)

        comparisons[isru_name] = {
            "isru_fraction": isru.isru_fraction,
            "earth_mass_tons": earth_mass,
            "optimal_subset": optimal["overall_best"],
            "best_low_risk": optimal["best_low_political_risk"],
            "full_10_site_campaign": {
                "years": full_campaign["campaign_years"],
                "launches": full_campaign["total_launches"],
                "cost_usd": full_campaign["total_cost_usd"],
            },
            "sweep": sweep["sweep_results"],
        }

    return comparisons


# ============================================================
# 4. Sensitivity: Launch Cadence & Cost
# ============================================================

def sensitivity_launch_cadence(
    isru_name: str = "moderate",
    multiplier_factors: List[float] = None,
) -> Dict:
    """
    Sensitivity analysis: multiply all site launch capacities by a factor.
    """
    if multiplier_factors is None:
        multiplier_factors = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0]

    isru = ISRU_SCENARIOS[isru_name]
    earth_mass = isru.earth_mass(100e6)

    results = []
    for factor in multiplier_factors:
        scaled_sites = []
        for site in LAUNCH_SITES_2050:
            scaled = SiteLaunchCapacity(
                name=site.name,
                country=site.country,
                latitude=site.latitude,
                longitude=site.longitude,
                base_payload_tons=site.base_payload_tons,
                max_launches_per_year=int(site.max_launches_per_year * factor),
                pad_count=site.pad_count,
                pad_reuse_days=site.pad_reuse_days,
                infrastructure_score=site.infrastructure_score,
                weather_reliability=site.weather_reliability,
                political_risk=site.political_risk,
            )
            scaled_sites.append(scaled)

        campaign = optimize_campaign_duration(scaled_sites, earth_mass)

        if campaign["feasible"]:
            results.append({
                "capacity_multiplier": factor,
                "campaign_years": campaign["campaign_years"],
                "total_launches": campaign["total_launches"],
                "total_cost_usd": campaign["total_cost_usd"],
            })

    return {
        "isru_scenario": isru_name,
        "earth_mass_tons": earth_mass,
        "baseline_capacity_tons": sum(s.effective_annual_capacity for s in LAUNCH_SITES_2050),
        "sensitivity_results": results,
    }


# ============================================================
# 5. Paper-Ready Results Generation
# ============================================================

def generate_paper_results() -> Dict:
    """
    Generate structured results suitable for paper tables.
    """
    isru = ISRU_SCENARIOS["moderate"]
    earth_mass = isru.earth_mass(100e6)

    # 1. Site physics table
    site_table = compute_site_physics_table()

    # 2. Optimal campaign under moderate ISRU
    optimal = find_optimal_site_subset(earth_mass, max_sites_to_evaluate=5)
    best_campaign = optimal["overall_best"]

    # 3. Multi-site sweep
    sweep = site_selection_sweep(earth_mass)

    # 4. Country/region diversity analysis
    campaign_full = optimize_campaign_duration(LAUNCH_SITES_2050, earth_mass)

    return {
        "scenario": "moderate_isru",
        "earth_mass_tons": earth_mass,
        "site_physics_table": site_table,
        "optimal_5_site_campaign": best_campaign,
        "full_10_site_campaign": {
            "years": campaign_full["campaign_years"],
            "launches": campaign_full["total_launches"],
            "cost_usd": campaign_full["total_cost_usd"],
            "cost_per_ton_usd": campaign_full["cost_per_ton_usd"],
        },
        "sweep_1_to_10_sites": sweep["sweep_results"],
        "key_findings": [
            f"Payload boost ranges from {site_table[-1]['payload_boost_factor']:.1%} (Alaska, 61.2°N) to {site_table[0]['payload_boost_factor']:.1%} (French Guiana, 5.2°N)",
            f"Optimal {best_campaign['n_sites']}-site subset achieves {best_campaign['campaign_years']} years for {earth_mass:.1e} t",
            f"French Guiana provides {site_table[0]['net_payload_tons']:.0f} t/launch vs {site_table[-1]['net_payload_tons']:.0f} t/launch for Alaska ({((site_table[0]['net_payload_tons']/site_table[-1]['net_payload_tons']-1)*100):.0f}% advantage)",
        ],
    }


# ============================================================
# 6. Verification
# ============================================================

def verify_round11(results: Dict) -> Dict:
    """Round 11 verification checks."""
    checks = []

    # 1. All 10 sites have positive payload boost
    for site in results.get("site_physics_table", []):
        boost = site["payload_boost_factor"]
        checks.append({
            "name": f"payload_boost_{site['name'].replace(' ', '_')}",
            "passed": boost >= 0,
            "detail": f"{site['name']}: boost={boost:.4f}"
        })

    # 2. Equatorial sites have higher boost than polar sites
    equatorial = [s for s in results.get("site_physics_table", [])
                  if abs(s["latitude"]) < 20]
    polar = [s for s in results.get("site_physics_table", [])
             if abs(s["latitude"]) > 50]
    if equatorial and polar:
        eq_boost = sum(s["payload_boost_factor"] for s in equatorial) / len(equatorial)
        po_boost = sum(s["payload_boost_factor"] for s in polar) / len(polar)
        checks.append({
            "name": "equatorial_boost_exceeds_polar",
            "passed": eq_boost > po_boost,
            "detail": f"equatorial_avg={eq_boost:.4f}, polar_avg={po_boost:.4f}"
        })

    # 3. More sites => shorter timeline (diminishing returns)
    sweep = results.get("sweep_1_to_10_sites", [])
    if len(sweep) >= 3:
        years_list = [s["campaign_years"] for s in sweep if s["campaign_years"] is not None]
        monotonic_decreasing = all(years_list[i] >= years_list[i+1] for i in range(len(years_list)-1))
        checks.append({
            "name": "more_sites_shortens_timeline",
            "passed": monotonic_decreasing,
            "detail": f"years_by_n_sites={years_list}"
        })
        # Diminishing returns: 1->2 sites saves more than 9->10
        if len(years_list) >= 10:
            saving_early = years_list[0] - years_list[1]
            saving_late = years_list[-2] - years_list[-1]
            checks.append({
                "name": "diminishing_returns_on_sites",
                "passed": saving_early > saving_late,
                "detail": f"saving_1to2={saving_early:.0f}yr, saving_9to10={saving_late:.0f}yr"
            })

    # 4. Cost per ton is consistent
    campaign = results.get("full_10_site_campaign", {})
    if campaign.get("cost_usd") and campaign.get("years"):
        cost_per_ton_from_total = campaign["cost_usd"] / (100e6 * 0.30)  # moderate ISRU
        checks.append({
            "name": "cost_per_ton_consistent",
            "passed": 1e6 <= cost_per_ton_from_total <= 5e6,
            "detail": f"cost_per_ton={cost_per_ton_from_total:.0f}"
        })

    # 5. French Guiana has highest or near-highest payload
    for s in results.get("site_physics_table", []):
        if s["name"] == "French Guiana":
            sorted_boosts = sorted([x["payload_boost_factor"] for x in results["site_physics_table"]], reverse=True)
            rank = sorted_boosts.index(s["payload_boost_factor"]) + 1
            checks.append({
                "name": "french_guiana_top_boost",
                "passed": rank <= 2,
                "detail": f"French Guiana boost={s['payload_boost_factor']:.4f}, rank={rank}/{len(sorted_boosts)}"
            })
            break

    # 6. Total launches is finite and positive
    if campaign.get("launches"):
        checks.append({
            "name": "launches_finite_positive",
            "passed": 0 < campaign["launches"] < 1e7,
            "detail": f"launches={campaign['launches']:,}"
        })

    n_passed = sum(1 for c in checks if c["passed"])
    return {
        "verification_round": 11,
        "n_passed": n_passed,
        "n_total": len(checks),
        "all_passed": n_passed == len(checks),
        "checks": checks,
    }


# ============================================================
# 7. Main
# ============================================================

def print_site_table(site_physics: List[Dict]):
    """Print the site physics comparison table."""
    print(f"\n{'Site':<20} {'Lat':<6} {'Base(t)':<10} {'Boost':<8} {'Net(t)':<10} {'Max/yr':<8} {'Cap(t/yr)':<12} {'Rel':<6}")
    print("-" * 85)
    for s in site_physics:
        print(f"{s['name']:<20} {s['latitude']:<6.1f} {s['base_payload_tons']:<10.0f} "
              f"{s['payload_boost_factor']:<8.4f} {s['net_payload_tons']:<10.1f} "
              f"{s['max_launches_per_year']:<8} {s['effective_annual_capacity_tons']:<12.0f} "
              f"{s['composite_reliability']:<6.3f}")


def print_sweep_results(sweep: List[Dict]):
    """Print site count sweep results."""
    print(f"\n{'Sites':<6} {'Names':<50} {'Cap(t/yr)':<12} {'Launches':<10} {'Years':<8} {'Cost($T)':<10}")
    print("-" * 100)
    for s in sweep:
        names = ", ".join(s["site_names"][:3])
        if len(s["site_names"]) > 3:
            names += f" +{len(s['site_names'])-3} more"
        print(f"{s['n_sites']:<6} {names:<50} {s['total_annual_capacity_tons']:<12.0f} "
              f"{s['total_launches']:<10,} {s['campaign_years']:<8} {s['total_cost_usd']/1e12:<10.2f}")


if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 80)
    print("ROUND 11: Launch Site Physics-Based Optimization")
    print("=" * 80)

    # 1. Site physics table
    print("\n--- Site Physics & Capacity ---")
    site_physics = compute_site_physics_table()
    print_site_table(site_physics)

    # 2. Campaign optimization (moderate ISRU)
    print("\n--- Campaign Optimization (Moderate ISRU) ---")
    isru = ISRU_SCENARIOS["moderate"]
    earth_mass = isru.earth_mass(100e6)
    print(f"Earth mass: {earth_mass:.2e} t")

    # Sweep 1-10 sites
    sweep = site_selection_sweep(earth_mass)
    print_sweep_results(sweep["sweep_results"])

    # 3. Optimal subset (up to 5 sites, all combinations)
    optimal = find_optimal_site_subset(earth_mass, max_sites_to_evaluate=5)
    print(f"\nOptimal subset: {optimal['overall_best']['sites']}")
    print(f"Best timeline: {optimal['overall_best']['campaign_years']} years")

    # 4. All ISRU scenarios comparison
    print("\n--- Comparison Across ISRU Scenarios ---")
    comparison = compare_launch_strategies_by_isru()
    for name, data in comparison.items():
        print(f"\n{name} (ISRU={data['isru_fraction']:.0%}):")
        print(f"  Earth mass: {data['earth_mass_tons']:.2e} t")
        opt = data['optimal_subset']
        print(f"  Optimal {opt['n_sites']} sites: {opt['campaign_years']} years, ${opt['total_cost_usd']/1e12:.2f}T")
        full = data['full_10_site_campaign']
        print(f"  All 10 sites: {full['years']} years, {full['launches']:,} launches, ${full['cost_usd']/1e12:.2f}T")

    # 5. Sensitivity analysis
    print("\n--- Launch Cadence Sensitivity ---")
    sens = sensitivity_launch_cadence("moderate")
    for r in sens["sensitivity_results"]:
        print(f"  {r['capacity_multiplier']:.2f}x: {r['campaign_years']} years, {r['total_launches']:,} launches")

    # 6. Paper-ready results
    paper_results = generate_paper_results()

    # Save all results
    output_data = {
        "round": 11,
        "problem": "2026_MCM_Problem_B",
        "site_physics_table": site_physics,
        "campaign_optimization": {
            "moderate_isru_earth_mass_tons": earth_mass,
            "sweep_1_to_10_sites": sweep["sweep_results"],
            "optimal_subset": optimal["overall_best"],
        },
        "isru_comparison": {
            name: {
                "isru_fraction": d["isru_fraction"],
                "earth_mass_tons": d["earth_mass_tons"],
                "optimal_years": d["optimal_subset"]["campaign_years"],
                "optimal_cost_t": round(d["optimal_subset"]["total_cost_usd"] / 1e12, 2) if d["optimal_subset"]["total_cost_usd"] else None,
                "optimal_sites": d["optimal_subset"]["sites"],
                "full_10_site_years": d["full_10_site_campaign"]["years"],
                "full_10_site_cost_t": round(d["full_10_site_campaign"]["cost_usd"] / 1e12, 2),
            }
            for name, d in comparison.items()
        },
        "sensitivity_launch_cadence": sens,
        "paper_results": paper_results,
    }

    save_results(output_data, os.path.join(output_dir, "round_011_results.json"))

    # 7. Verification
    verification = verify_round11(paper_results)
    print(f"\n>>> Verification: {verification['n_passed']}/{verification['n_total']} passed")
    for c in verification["checks"]:
        status = "✅" if c["passed"] else "❌"
        print(f"  {status} {c['name']}: {c['detail']}")

    save_results(verification, os.path.join(output_dir, "verification_round_011.json"))

    # Final summary
    if verification["all_passed"]:
        print(f"\n✅ ALL {verification['n_total']} VERIFICATION CHECKS PASSED")
    else:
        print(f"\n⚠️  {verification['n_passed']}/{verification['n_total']} passed")

    print("\n--- Round 11 Key Results ---")
    print(f"Physics-based payload boost: {site_physics[0]['payload_boost_factor']:.1%} (best) to {site_physics[-1]['payload_boost_factor']:.1%} (worst)")
    print(f"Optimal site subset: {optimal['overall_best']['sites']}")
    print(f"Best rocket-only timeline (moderate ISRU): {optimal['overall_best']['campaign_years']} years")
    print(f"Full 10-site cost: ${campaign_full['total_cost_usd']/1e12:.2f}T" if 'campaign_full' in dir() else "")
