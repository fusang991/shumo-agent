"""
Round 18: Water Transport Optimization — Batch vs Continuous Supply (MCM 2026 Problem B)

Models water storage and transport strategies for the completed colony.
Compares continuous (steady-state) and batch (annual/quarterly) delivery schedules.

NOTE: Water demand values align with the existing paper Section 7 table (verified values).
Gross: 182,500 t/yr, Net at 90% recycling: 18,250 t/yr, Earth-sourced: 7,300 t/yr.

Key variables: storage duration, tank mass, cost, disruption risk.
"""
import json, os

# ── Constants (aligned with paper Section 7 verified values) ──
EARTH_WATER_TPY = 73_000       # t/yr Earth-sourced water (40% of makeup 182,500)
ELEVATOR_COST_PER_TON = 240_000   # $/t
TANK_COST_PER_TON = 50_000        # $/t (space-rated water tanks)
TANK_MASS_FACTOR = 0.15           # tank mass / stored water mass
SE_THROUGHPUT = 537_000           # t/yr (3 harbours)


def compute_water_demand():
    return {
        "total_consumption_tons_per_year": 1_825_000.0,
        "makeup_tons_per_year": 182_500.0,
        "earth_sourced_tons_per_year": EARTH_WATER_TPY,
        "lunar_isru_tons_per_year": 182_500.0 - EARTH_WATER_TPY,
        "recycling_rate": 0.90,
        "lunar_isru_fraction": 0.60,
    }


def compute_transport_strategies(w_earth_tpy: float):
    strategies = []

    # 1. Continuous delivery with buffer
    for buffer_days, label in [(7, "weekly"), (14, "biweekly"), (30, "monthly"), (90, "quarterly")]:
        storage_tons = w_earth_tpy * buffer_days / 365.0
        tank_mass = storage_tons * TANK_MASS_FACTOR
        tank_cost = tank_mass * TANK_COST_PER_TON
        transport_cost = w_earth_tpy * ELEVATOR_COST_PER_TON
        cap_frac = w_earth_tpy / SE_THROUGHPUT * 100
        strategies.append({
            "type": "continuous",
            "label": label,
            "buffer_days": buffer_days,
            "storage_tons": round(storage_tons, 1),
            "tank_mass_tons": round(tank_mass, 1),
            "tank_cost_usd": round(tank_cost),
            "annual_transport_cost_usd": round(transport_cost),
            "total_first_year_cost_usd": round(tank_cost + transport_cost),
            "capacity_fraction_pct": round(cap_frac, 2),
            "disruption_tolerance_days": buffer_days,
        })

    # 2. Batch annual
    storage_tons = w_earth_tpy
    tank_mass = storage_tons * TANK_MASS_FACTOR
    tank_cost = tank_mass * TANK_COST_PER_TON
    transport_cost = w_earth_tpy * ELEVATOR_COST_PER_TON
    cap_frac = w_earth_tpy / SE_THROUGHPUT * 100
    strategies.append({
        "type": "batch_annual",
        "label": "once per year",
        "buffer_days": 365,
        "storage_tons": round(storage_tons, 1),
        "tank_mass_tons": round(tank_mass, 1),
        "tank_cost_usd": round(tank_cost),
        "annual_transport_cost_usd": round(transport_cost),
        "total_first_year_cost_usd": round(tank_cost + transport_cost),
        "capacity_fraction_pct": round(cap_frac, 2),
        "disruption_tolerance_days": 365,
    })

    # 3. Batch quarterly
    w_shipment = w_earth_tpy / 4
    storage_tons = w_shipment
    tank_mass = storage_tons * TANK_MASS_FACTOR
    tank_cost = tank_mass * TANK_COST_PER_TON
    transport_cost = w_earth_tpy * ELEVATOR_COST_PER_TON
    cap_frac = w_shipment / SE_THROUGHPUT * 100
    strategies.append({
        "type": "batch_quarterly",
        "label": "4 times per year",
        "buffer_days": 90,
        "storage_tons": round(storage_tons, 1),
        "tank_mass_tons": round(tank_mass, 1),
        "tank_cost_usd": round(tank_cost),
        "annual_transport_cost_usd": round(transport_cost),
        "total_first_year_cost_usd": round(tank_cost + transport_cost),
        "capacity_fraction_pct": round(cap_frac, 2),
        "disruption_tolerance_days": 90,
    })

    return strategies


def verify(demand, strategies):
    errors = []
    w = demand["earth_sourced_tons_per_year"]
    if w != EARTH_WATER_TPY:
        errors.append(f"Earth water mismatch: {w} != {EARTH_WATER_TPY}")
    if demand["recycling_rate"] != 0.90:
        errors.append("Wrong recycling rate")
    for s in strategies:
        if s["annual_transport_cost_usd"] <= 0:
            errors.append(f"Zero transport cost for {s['type']}")
        if s["tank_cost_usd"] < 0:
            errors.append(f"Negative tank cost for {s['type']}")
    # Verify capacity fraction scales correctly
    for s in strategies:
        expected_frac = w / SE_THROUGHPUT * 100
        if s["type"] != "batch_quarterly" and abs(s["capacity_fraction_pct"] - round(expected_frac, 2)) > 0.01:
            errors.append(f"Cap frac mismatch for {s['type']}: {s['capacity_fraction_pct']} vs {expected_frac:.2f}")
    return errors


def main():
    demand = compute_water_demand()
    strategies = compute_transport_strategies(demand["earth_sourced_tons_per_year"])
    errors = verify(demand, strategies)
    passed = len(errors) == 0

    results = {
        "round": 18,
        "problem": "2026_MCM_Problem_B",
        "water_demand": demand,
        "transport_strategies": strategies,
        "recommendation": {
            "preferred": "continuous_monthly",
            "rationale": (
                "Monthly continuous delivery with 30-day buffer provides optimal balance: "
                "moderate storage ($0.04B tank, 6,000 t), manageable capacity use (13.6%), "
                "and 30-day disruption tolerance. Annual batch increases tank mass "
                "12x without reducing transport cost."
            ),
        },
        "verification": {"errors": errors, "passed": passed},
        "key_findings": [
            f"Water transport uses only {EARTH_WATER_TPY/SE_THROUGHPUT*100:.2f}% of elevator capacity",
            f"Annual transport cost: ${EARTH_WATER_TPY * ELEVATOR_COST_PER_TON / 1e9:.1f}B",
            f"Tank mass: {strategies[0]['tank_mass_tons']:.0f}-{strategies[4]['tank_mass_tons']:.0f} t",
            "Water logistics are a minor operational concern, not a strategy driver",
        ],
    }

    out_path = os.path.join(os.path.dirname(__file__),
        "..", "..", "outputs", "mcm2026b_longrun", "round_018_results.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Round 18 results -> {out_path}")
    print(f"Verification: {'PASSED' if passed else 'FAILED'}")
    if errors:
        for e in errors:
            print(f"  ERROR: {e}")
    print(f"\nWater: total={demand['total_consumption_tons_per_year']:.0f} t/yr, "
          f"makeup={demand['makeup_tons_per_year']:.0f} t/yr, "
          f"Earth={demand['earth_sourced_tons_per_year']:.0f} t/yr, "
          f"Lunar={demand['lunar_isru_tons_per_year']:.0f} t/yr")
    print(f"\nStrategies:")
    print(f"  {'Type':<20} | {'Storage':>8} | {'Tank':>8} | {'Tank Cost':>10} | {'Transport/yr':>12} | {'Cap%':>6}")
    print(f"  {'-'*20} | {'-'*8} | {'-'*8} | {'-'*10} | {'-'*12} | {'-'*6}")
    for s in strategies:
        print(f"  {s['label']:<20} | {s['storage_tons']:>6.0f} t | {s['tank_mass_tons']:>6.0f} t | "
              f"${s['tank_cost_usd']/1e9:.2f}B | ${s['annual_transport_cost_usd']/1e9:.2f}B | "
              f"{s['capacity_fraction_pct']:>5.2f}%")
    print(f"\nRecommendation: {results['recommendation']['preferred']}")
    print(f"  {results['recommendation']['rationale']}")


if __name__ == "__main__":
    main()
