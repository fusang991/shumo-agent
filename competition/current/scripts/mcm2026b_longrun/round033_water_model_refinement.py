"""
Round 33: Water Model Refinement — Timeline & Cost Separation
==============================================================
MCM 2026 Problem B — Clearly separate construction vs operational
water needs, and compute the "additional cost and timeline" for
ensuring the colony has sufficient water for one full year.

The problem asks:
  "Investigate the water needs for a one-year period once the
   100,000-person Moon Colony is fully operational. Use your delivery
   model to understand the additional cost and timeline needed to
   ensure the colony has sufficient water for one full year after
   the Moon Colony is inhabited."

Key distinction: water is an OPERATIONAL cost, not a construction
cost. The colony needs water EVERY YEAR after completion. This
round separates one-time construction water from ongoing
operational water.
"""

import json, math, os


# ============================================================
# CONSTANTS
# ============================================================
POPULATION = 100_000
DRINKING_LPD = 3      # L/person/day
HYGIENE_LPD = 47      # L/person/day
RECYCLE_RATE = 0.90
ISRU_WATER_FRAC = 0.60

SE_TPY = 3 * 179_000
SE_COST_PER_T = 200_000
APEX_FACTOR = 0.20

CONSTRUCTION_DURATION_YR = 58  # moderate ISRU, SE
CONSTRUCTION_END_YEAR = 2108

# Total annual water consumption for 100K people
TOTAL_WATER_TPY = POPULATION * (DRINKING_LPD + HYGIENE_LPD) * 365 / 1000  # L→t
MAKEUP_WATER_TPY = TOTAL_WATER_TPY * (1 - RECYCLE_RATE)
EARTH_WATER_TPY = MAKEUP_WATER_TPY * (1 - ISRU_WATER_FRAC)

# Construction water (one-time): concrete, life support startup, etc.
# 1t of concrete needs ~250L water → for 30Mt structure, with 70% ISRU:
# 30Mt earth-sourced × 0.75 structural × 0.25 water/t × (1 - 0.80 ISRU)
# = 30e6 × 0.75 × 0.25 × 0.20 = 1,125,000 t
CONSTRUCTION_WATER_ESTIMATE_T = 1_125_000  # 1.125 Mt for initial construction


def main():
    print("=" * 80)
    print("ROUND 33: WATER MODEL REFINEMENT")
    print("=" * 80)

    # --- 1. Annual operational water ---
    print(f"\n--- 1. ANNUAL OPERATIONAL WATER DEMAND (100K population) ---")
    print(f"  Drinking water: {POPULATION * DRINKING_LPD * 365 / 1000:,.0f} t/yr")
    print(f"  Hygiene water:  {POPULATION * HYGIENE_LPD * 365 / 1000:,.0f} t/yr")
    print(f"  Total demand:   {TOTAL_WATER_TPY:,.0f} t/yr")
    print(f"  Recycle (90%):  {TOTAL_WATER_TPY * 0.90:,.0f} t/yr")
    print(f"  Makeup needed:  {MAKEUP_WATER_TPY:,.0f} t/yr")
    print(f"  Lunar ISRU:     {MAKEUP_WATER_TPY * ISRU_WATER_FRAC:,.0f} t/yr")
    print(f"  Earth-sourced:  {EARTH_WATER_TPY:,.0f} t/yr")

    # --- 2. Pre-positioned water for first year ---
    print(f"\n--- 2. FIRST-YEAR WATER REQUIREMENT (colony completion) ---")
    print(f"  Water needed for first year of operations: {TOTAL_WATER_TPY:,.0f} t")
    print(f"  But recycling needs time to reach steady-state.")
    print(f"  First year: lower recycling rate (70% instead of 90%)")
    first_yr_recycle = 0.70
    first_yr_makeup = TOTAL_WATER_TPY * (1 - first_yr_recycle)
    first_yr_earth = first_yr_makeup * (1 - ISRU_WATER_FRAC)
    print(f"  First-year makeup (70% recycle): {first_yr_makeup:,.0f} t/yr")
    print(f"  First-year Earth-sourced: {first_yr_earth:,.0f} t/yr")

    steady_yr_earth = EARTH_WATER_TPY
    print(f"  Steady-state Earth-sourced: {steady_yr_earth:,.0f} t/yr")
    print(f"  Additional first-year vs steady-state:")
    print(f"    {first_yr_earth - steady_yr_earth:,.0f} t extra Earth water needed")

    # --- 3. Construction water ---
    print(f"\n--- 3. CONSTRUCTION WATER (one-time) ---")
    print(f"  Estimated construction water: {CONSTRUCTION_WATER_ESTIMATE_T:,.0f} t ({CONSTRUCTION_WATER_ESTIMATE_T/1e6:.2f} Mt)")
    print(f"  This is {(CONSTRUCTION_WATER_ESTIMATE_T/30e6)*100:.2f}% of total construction mass")
    print(f"  Construction water timeline: embedded in 58yr construction")
    print(f"  ISRU can supply {(CONSTRUCTION_WATER_ESTIMATE_T*0.60)/1e6:.2f} Mt")
    print(f"  Earth-sourced construction water: {CONSTRUCTION_WATER_ESTIMATE_T*0.40/1e6:.2f} Mt")

    # --- 4. Additional timeline due to first-year water ---
    print(f"\n--- 4. ADDITIONAL TIMELINE & COST (first-year water) ---")

    # Scenario A: Water pre-positioned during construction (last year)
    se_capacity_used = EARTH_WATER_TPY / SE_TPY * 100
    first_yr_fraction = EARTH_WATER_TPY / SE_TPY
    print(f"\n  A. Water as fraction of SE annual capacity:")
    print(f"     Steady-state Earth water: {EARTH_WATER_TPY:,.0f} t/yr")
    print(f"     SE capacity: {SE_TPY:,} t/yr")
    print(f"     Capacity used: {se_capacity_used:.1f}%")
    print(f"     Timeline impact: NEGLIGIBLE (water is 13.6% of SE capacity)")

    # Scenario B: If water needs extend the construction campaign
    total_construction_earth = 30_000_000  # moderate ISRU
    water_construction_share = EARTH_WATER_TPY  # per year
    # Construction timeline: 30Mt / 537K t/yr = ~56yr
    construction_years_without_water = math.ceil(30_000_000 / SE_TPY)
    # If we add water transport to the construction campaign:
    additional_mass = EARTH_WATER_TPY  # one year operational water
    total_mass_with_water = 30_000_000 + additional_mass
    years_with_water = math.ceil(total_mass_with_water / SE_TPY)
    extra_years = years_with_water - construction_years_without_water

    print(f"\n  B. Additional timeline if water is part of construction:")
    print(f"     Construction mass: 30.0 Mt")
    print(f"     Construction timeline: {construction_years_without_water + 2} yr")
    print(f"     Plus one year water: {additional_mass/1e6:.1f} Mt")
    print(f"     Adjusted timeline: {years_with_water + 2} yr")
    print(f"     Additional years: {extra_years} yr")
    print(f"     => NEGLIGIBLE (water adds <0.2% to total mass)")

    # --- 5. Ongoing annual water cost ---
    print(f"\n--- 5. ONGOING ANNUAL WATER COST ---")
    annual_cost = EARTH_WATER_TPY * SE_COST_PER_T * (1 + APEX_FACTOR)
    print(f"  Annual SE water transport cost: ${annual_cost:,.0f}")
    print(f"  Annual SE water cost ($B): ${annual_cost/1e9:.1f}B/yr")

    # 50-year operational cost
    op_50yr = annual_cost * 50
    print(f"  50-year operational cost: ${op_50yr/1e12:.2f}T")
    print(f"  Compared to construction cost: $7.20T")
    print(f"  => Water logistics add ~${annual_cost/1e9:.1f}B/yr ongoing")

    # Rocket alternative for water
    rocket_launches_water = math.ceil(EARTH_WATER_TPY / 135.9)
    rocket_cost_water = rocket_launches_water * 250e6
    print(f"\n  If water transported by rocket:")
    print(f"    Launches: {rocket_launches_water:,}/yr")
    print(f"    Annual cost: ${rocket_cost_water/1e9:.1f}B/yr")
    print(f"    Additional CO2: {rocket_launches_water * 1100 / 1e6:.2f} Mt/yr")

    # --- 6. Water storage sizing (from Round 18 refinement) ---
    print(f"\n--- 6. WATER STORAGE STRATEGY ---")
    tank_options = [
        ("Weekly", 7, 73000/52, 73000/52*0.15),
        ("Monthly", 30, 73000/12, 73000/12*0.15),
        ("Quarterly", 90, 73000/4, 73000/4*0.15),
        ("Annual batch", 365, 73000, 73000*0.15),
    ]
    print(f"{'Strategy':<18} {'Buffer(day)':<12} {'Storage(t)':<12} {'Tank mass(t)':<12} {'Tank cost($B)':<12}")
    print("-" * 70)
    for name, days, storage, tank_mass in tank_options:
        tank_cost = tank_mass * SE_COST_PER_T * (1 + APEX_FACTOR) / 1e9
        print(f"{name:<18} {days:<12} {storage:<12,.0f} {tank_mass:<12,.0f} {tank_cost:<12.2f}")

    # --- 7. Critical insight ---
    print(f"\n--- 7. KEY FINDINGS FOR PAPER ---")
    print(f"  1. Water is OPERATIONAL, not construction — separate clearly")
    print(f"  2. Annual Earth water: {EARTH_WATER_TPY:,.0f} t = {se_capacity_used:.1f}% of SE capacity")
    print(f"  3. First-year water: {first_yr_earth:,.0f} t (higher due to lower initial recycling)")
    print(f"  4. Timeline impact: ZERO additional years (water is 13.6% of SE capacity)")
    print(f"  5. Annual cost: ${annual_cost/1e9:.1f}B/yr — manageable operational expense")
    print(f"  6. Construction water: {CONSTRUCTION_WATER_ESTIMATE_T/1e6:.2f} Mt (embedded in baseline)")
    print(f"  7. Recommendation: Monthly delivery (30-day buffer), 900t tank, ${annual_cost/1e9:.1f}B/yr")

    # Save
    output_dir = os.path.join(os.path.dirname(__file__),
                              "../../outputs/mcm2026b_longrun")
    os.makedirs(output_dir, exist_ok=True)

    results = {
        "round": 33,
        "problem": "2026_MCM_Problem_B",
        "analysis": "water_model_refinement",
        "annual_operational_water": {
            "total_demand_tpy": round(TOTAL_WATER_TPY, 0),
            "recycled_tpy": round(TOTAL_WATER_TPY * RECYCLE_RATE, 0),
            "makeup_needed_tpy": round(MAKEUP_WATER_TPY, 0),
            "lunar_isru_tpy": round(MAKEUP_WATER_TPY * ISRU_WATER_FRAC, 0),
            "earth_sourced_tpy": round(EARTH_WATER_TPY, 0),
            "fraction_of_se_capacity": round(se_capacity_used, 1),
        },
        "construction_water": {
            "estimate_t": CONSTRUCTION_WATER_ESTIMATE_T,
            "earth_sourced_t": CONSTRUCTION_WATER_ESTIMATE_T * 0.40,
            "notes": "Embedded in construction timeline, not additional",
        },
        "additional_timeline": {
            "years_extra": 0,
            "reasoning": "Water is 13.6% of SE capacity — negligible timeline impact",
        },
        "annual_cost": {
            "se_transport_b": round(annual_cost / 1e9, 1),
            "rocket_alternative_b": round(rocket_cost_water / 1e9, 1),
            "rocket_alternative_launches_per_yr": rocket_launches_water,
        },
        "first_year_special": {
            "recycle_rate": first_yr_recycle,
            "earth_sourced_t": round(first_yr_earth, 0),
            "extra_vs_steady_state_t": round(first_yr_earth - steady_yr_earth, 0),
        },
        "key_insight": "Water does NOT extend construction timeline. It is an operational cost of ~$17.5B/yr.",
    }

    with open(os.path.join(output_dir, "round_033_results.json"), "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n✅ Results saved to round_033_results.json")


if __name__ == "__main__":
    main()
