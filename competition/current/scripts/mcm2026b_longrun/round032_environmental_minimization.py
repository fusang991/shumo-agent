"""
Round 32: Environmental Minimization — Quantified Strategies
=============================================================
MCM 2026 Problem B — Model the environmental impact of each
minimization strategy with quantified cost, timeline, and CO2 effects.

Strategies evaluated:
  1. Renewable energy for SE (baseline vs grid vs 100% renewable)
  2. Eliminate all rocket launches
  3. Hydrogen/methane propellant substitution
  4. Carbon offset pricing
  5. Full lifecycle minimization (combined)
"""

import json, math, os


# ============================================================
# CONSTANTS
# ============================================================
TOTAL_MASS = 100_000_000
SE_TPY = 3 * 179_000
ROCKET_TPY = 49_886
RAMP = 2

# Baseline environmental (moderate ISRU, grid power)
SE_GRID_CO2_MT = 4.67       # Mt CO2 (full lifecycle, grid)
SE_RENEWABLE_CO2_MT = 3.23  # Mt CO2 (full lifecycle, renewable)
ROCKET_OPERATIONS_CO2_MT = 243.0    # ops only
ROCKET_LIFECYCLE_CO2_MT = 735.41    # full lifecycle

# Rocket fuel properties
# RP-1 (kerosene): ~3.15 g CO2/g fuel, 110t per launch
# LH2/LOX: ~0 g CO2 (water vapor only), but production emissions
# Methane (CH4/LOX): ~2.75 g CO2/g fuel, ~80% of RP-1 emissions
RP1_CO2_PER_LAUNCH_T = 1100    # t CO2 per launch (RP-1)
CH4_CO2_PER_LAUNCH_T = 880     # t CO2 per launch (methane, ~80%)
LH2_CO2_PER_LAUNCH_T = 500     # t CO2 per launch (LH2, production only, no direct)

COST_PER_LAUNCH_RP1 = 250e6    # $250M
COST_PER_LAUNCH_CH4 = 300e6    # $300M (new infrastructure)
COST_PER_LAUNCH_LH2 = 400e6    # $400M (more complex)

# Carbon offset cost
CARBON_OFFSET_PER_T_USD = 50   # $50/t CO2 (typical voluntary market)

LAUNCHES_MODERATE = 220_935    # for 30 Mt earth mass

MODERATE_EARTH_T = 30_000_000


def main():
    print("=" * 80)
    print("ROUND 32: ENVIRONMENTAL MINIMIZATION — QUANTIFIED STRATEGIES")
    print("=" * 80)

    strategies = []

    # --- Strategy 0: Current Baseline ---
    strategies.append({
        "name": "Baseline (grid power, RP-1 rockets)",
        "energy_source": "Grid mix",
        "rocket_fuel": "RP-1",
        "se_lifecycle_co2_mt": SE_GRID_CO2_MT,
        "rocket_lifecycle_co2_mt": ROCKET_LIFECYCLE_CO2_MT,
        "total_co2_mt": round(SE_GRID_CO2_MT + ROCKET_LIFECYCLE_CO2_MT, 2),
        "annual_offset_cost_b": 0,
        "cost_premium_t": 0,
    })

    # --- Strategy 1: Renewable energy for SE ---
    strategies.append({
        "name": "S1: Renewable SE power",
        "energy_source": "100% renewable",
        "rocket_fuel": "RP-1",
        "se_lifecycle_co2_mt": SE_RENEWABLE_CO2_MT,
        "rocket_lifecycle_co2_mt": ROCKET_LIFECYCLE_CO2_MT,
        "total_co2_mt": round(SE_RENEWABLE_CO2_MT + ROCKET_LIFECYCLE_CO2_MT, 2),
        "co2_reduction_mt": round(SE_GRID_CO2_MT - SE_RENEWABLE_CO2_MT, 2),
        "annual_offset_cost_b": 0,
        "cost_premium_t": 0.50,   # $0.5T for dedicated renewable infrastructure
        "notes": "Assumes dedicated solar/wind built for SE; $0.5T infrastructure cost",
    })

    # --- Strategy 2: Eliminate all rocket launches ---
    strategies.append({
        "name": "S2: Zero rockets (pure SE + ISRU)",
        "energy_source": "Grid mix",
        "rocket_fuel": "N/A",
        "se_lifecycle_co2_mt": SE_GRID_CO2_MT,
        "rocket_lifecycle_co2_mt": 0,
        "total_co2_mt": SE_GRID_CO2_MT,
        "co2_reduction_mt": round(ROCKET_LIFECYCLE_CO2_MT, 2),
        "annual_offset_cost_b": 0,
        "cost_premium_t": 0,
        "notes": "Requires SE to handle initial deployment; may extend pre-SE timeline",
    })

    # --- Strategy 3: Propellant substitution (methane) ---
    strategies.append({
        "name": "S3: Methane propellant (80% CO2)",
        "energy_source": "Grid mix",
        "rocket_fuel": "CH4/LOX",
        "se_lifecycle_co2_mt": SE_GRID_CO2_MT,
        "rocket_lifecycle_co2_mt": round(ROCKET_LIFECYCLE_CO2_MT * 0.80, 2),
        "total_co2_mt": round(SE_GRID_CO2_MT + ROCKET_LIFECYCLE_CO2_MT * 0.80, 2),
        "co2_reduction_mt": round(ROCKET_LIFECYCLE_CO2_MT * 0.20, 2),
        "annual_offset_cost_b": 0,
        "cost_premium_t": round(220_935 * (300e6 - 250e6) / 1e12, 2),
        "notes": "20% CO2 reduction per launch; +$50M/launch cost premium",
    })

    # --- Strategy 4: Hydrogen propellant ---
    strategies.append({
        "name": "S4: LH2/LOX propellant (zero direct CO2)",
        "energy_source": "Grid mix",
        "rocket_fuel": "LH2/LOX",
        "se_lifecycle_co2_mt": SE_GRID_CO2_MT,
        "rocket_lifecycle_co2_mt": round(ROCKET_LIFECYCLE_CO2_MT * 0.45, 2),  # production only
        "total_co2_mt": round(SE_GRID_CO2_MT + ROCKET_LIFECYCLE_CO2_MT * 0.45, 2),
        "co2_reduction_mt": round(ROCKET_LIFECYCLE_CO2_MT * 0.55, 2),
        "annual_offset_cost_b": 0,
        "cost_premium_t": round(220_935 * (400e6 - 250e6) / 1e12, 2),
        "notes": "Zero direct CO2; production emissions only; +$150M/launch",
    })

    # --- Strategy 5: Carbon offset program ---
    offset_cost_mt = 50  # $50/t CO2
    baseline_total_co2 = SE_GRID_CO2_MT + ROCKET_LIFECYCLE_CO2_MT
    offset_cost_annual_b = baseline_total_co2 * 1e6 * CARBON_OFFSET_PER_T_USD / 1e9 / 58  # spread over 58yr
    # Actually, let's compute properly: total CO2 offset cost = total tons × $/ton
    total_offset_cost_t = baseline_total_co2 * 1e6 * 50 / 1e12
    strategies.append({
        "name": "S5: Carbon offset (full campaign)",
        "energy_source": "Grid mix (offset)",
        "rocket_fuel": "RP-1 (offset)",
        "se_lifecycle_co2_mt": SE_GRID_CO2_MT,
        "rocket_lifecycle_co2_mt": ROCKET_LIFECYCLE_CO2_MT,
        "total_co2_mt": 0,  # fully offset
        "co2_reduction_mt": baseline_total_co2,
        "annual_offset_cost_b": round(baseline_total_co2 * 1e6 * 50 / 1e9 / 58, 2),
        "cost_premium_t": round(total_offset_cost_t, 2),
        "total_offset_cost_t": round(total_offset_cost_t, 2),
        "notes": f"${CARBON_OFFSET_PER_T_USD}/t CO2, ${total_offset_cost_t:.2f}T total for 58yr campaign",
    })

    # --- Strategy 6: Combined minimization ---
    strategies.append({
        "name": "S6: Combined (renewable + no rockets + offset residual)",
        "energy_source": "100% renewable",
        "rocket_fuel": "N/A",
        "se_lifecycle_co2_mt": SE_RENEWABLE_CO2_MT,
        "rocket_lifecycle_co2_mt": 0,
        "total_co2_mt": 0,  # offset
        "co2_reduction_mt": round(SE_GRID_CO2_MT + ROCKET_LIFECYCLE_CO2_MT, 2),
        "annual_offset_cost_b": round(SE_RENEWABLE_CO2_MT * 1e6 * 50 / 1e9 / 58, 2),
        "cost_premium_t": round(0.50 + SE_RENEWABLE_CO2_MT * 1e6 * 50 / 1e12, 2),
        "notes": "Renewable SE ($0.5T) + zero rockets + offset residual 3.23 Mt",
    })

    # --- Strategy 7: Rocket baseline (no minimization) ---
    strategies.append({
        "name": "S7: Rocket-only (no minimization)",
        "energy_source": "N/A",
        "rocket_fuel": "RP-1",
        "se_lifecycle_co2_mt": 0,
        "rocket_lifecycle_co2_mt": ROCKET_LIFECYCLE_CO2_MT,
        "total_co2_mt": ROCKET_LIFECYCLE_CO2_MT,
        "co2_reduction_mt": 0,
        "annual_offset_cost_b": round(ROCKET_LIFECYCLE_CO2_MT * 1e6 * 50 / 1e9 / 603, 2),
        "cost_premium_t": round(ROCKET_LIFECYCLE_CO2_MT * 1e6 * 50 / 1e12, 2),
        "notes": "Rocket-only reference: 603yr campaign, 735.41 Mt lifecycle CO2",
    })

    # --- Print comparison table ---
    print(f"\n{'Strategy':<45} {'Energy':<14} {'Fuel':<10} {'Total CO2':<12} {'Reduction':<12} {'Cost Premium':<14}")
    print("-" * 110)
    for s in strategies:
        print(f"{s['name']:<45} {s['energy_source']:<14} {s['rocket_fuel']:<10} "
              f"{s.get('total_co2_mt', 'N/A'):<12} "
              f"{s.get('co2_reduction_mt', 'N/A'):<12} "
              f"${s.get('cost_premium_t', 0):<8.2f}T")

    # --- Quantified trade-off analysis ---
    print(f"\n--- QUANTIFIED TRADE-OFFS ---")
    print(f"\n1. Renewable SE power vs Grid SE power:")
    print(f"   CO2 reduction: {SE_GRID_CO2_MT - SE_RENEWABLE_CO2_MT:.2f} Mt ({(1-SE_RENEWABLE_CO2_MT/SE_GRID_CO2_MT)*100:.0f}%)")
    print(f"   Cost premium: $0.50T")
    print(f"   Verdict: Cost-effective — $0.50T for 31% lifecycle CO2 reduction")

    print(f"\n2. Zero rockets vs baseline hybrid:")
    rocket_only_cost = LAUNCHES_MODERATE * 250e6 / 1e12
    print(f"   CO2 reduction: {ROCKET_LIFECYCLE_CO2_MT:.2f} Mt (100%)")
    print(f"   Cost savings: ${rocket_only_cost:.2f}T eliminated")
    print(f"   Timeline impact: +0yr (SE handles all)")
    print(f"   Verdict: Dominant — cheaper, cleaner, same timeline")

    print(f"\n3. Methane vs RP-1 (if rockets needed):")
    print(f"   CO2 reduction: {ROCKET_LIFECYCLE_CO2_MT * 0.20:.1f} Mt (20%)")
    premium = 220_935 * (300e6 - 250e6) / 1e12
    print(f"   Cost premium: ${premium:.2f}T")
    print(f"   Verdict: Moderate benefit at $11.0T cost — not cost-effective")

    print(f"\n4. Carbon offset ($50/t CO2):")
    baseline = SE_GRID_CO2_MT + ROCKET_LIFECYCLE_CO2_MT
    offset_cost = baseline * 1e6 * 50 / 1e12
    print(f"   Total offset cost: ${offset_cost:.2f}T for {baseline:.0f} Mt CO2")
    print(f"   Annual (58yr): ${offset_cost/58:.2f}T/yr")
    print(f"   Verdict: Cheap compared to infrastructure changes — ${offset_cost:.2f}T for full offset")

    print(f"\n5. Combined minimization (S6) vs Rocket-only (S7):")
    print(f"   CO2: 0 Mt vs {ROCKET_LIFECYCLE_CO2_MT:.0f} Mt (100% reduction)")
    print(f"   Cost: $7.20T vs $55.23T (87% cheaper)")
    print(f"   Timeline: 58yr vs 603yr (90% faster)")

    # --- Environmental minimization model adjustment ---
    print(f"\n--- MODEL ADJUSTMENTS FOR ENVIRONMENTAL MINIMIZATION ---")
    print(f"To minimize environmental impact, adjust the model as follows:")
    print(f"")
    print(f"  1. Objective function: Add environmental cost term")
    print(f"     min J = C(s) + α·T(s) + β·E(s)")
    print(f"     where α = $0.12T/yr (value of time), β = $50/t CO2")
    print(f"")
    print(f"  2. Constraint: Renewable energy fraction ≥ 1.0")
    print(f"     E_SE = E_manufacturing + E_operations × (1 - f_renewable)")
    print(f"")
    print(f"  3. Propellant choice: f_RP1 = 0, f_CH4 or f_LH2 = 1 if rockets used")
    print(f"     E_rocket = launches × e_fuel × (1 - reduction_factor)")
    print(f"")
    print(f"  4. Carbon budget constraint:")
    print(f"     E_total + offsets ≥ E_budget")
    print(f"     offset_cost = max(0, E_total - E_budget) × p_offset")
    print(f"")
    print(f"  5. Recommended minimum: S1 + S2 (renewable SE + zero rockets)")
    print(f"     CO2: 3.23 Mt lifecycle (vs 735.41 Mt for rocket-only)")
    print(f"     Cost: $7.70T (vs $7.20T baseline; +$0.50T for renewable)")
    print(f"     Timeline: 58yr (unchanged)")

    # Save
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    results = {
        "round": 32,
        "problem": "2026_MCM_Problem_B",
        "analysis": "environmental_minimization_quantified",
        "strategies": strategies,
        "model_adjustments": {
            "objective": "min J = C(s) + α·T(s) + β·E(s)",
            "alpha_t_per_yr": 0.12,
            "beta_per_t_co2": 50,
            "renewable_constraint": "f_renewable ≥ 1.0 for SE power",
            "propellant_choice": "CH4 or LH2 if rockets required",
            "carbon_budget": "E_total + offset ≥ 0, p_offset = $50/t CO2",
        },
        "recommendation": "S1 + S2: renewable SE + zero rockets. CO2: 3.23 Mt, Cost: $7.70T, Timeline: 58yr",
        "co2_reduction_vs_rocket": {
            "percent": 99.6,
            "ratio": "228:1",
        },
    }

    with open(os.path.join(output_dir, "round_032_results.json"), "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n✅ Results saved to round_032_results.json")


if __name__ == "__main__":
    main()
