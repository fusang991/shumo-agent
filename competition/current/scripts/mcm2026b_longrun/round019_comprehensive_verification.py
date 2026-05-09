"""
Round 19: Final Comprehensive Verification (MCM 2026 Problem B)
Cross-checks paper values against model JSON outputs across all rounds.
"""
import json, os, sys

BASE = os.path.dirname(__file__)
OUT = os.path.join(BASE, "..", "..", "outputs", "mcm2026b_longrun")
CHECKED = 0
PASSED = 0
FAILED = []

def check(name, ok, detail=""):
    global CHECKED, PASSED
    CHECKED += 1
    if ok:
        PASSED += 1
        print(f"  ✅ {name}")
    else:
        print(f"  ❌ {name}: {detail}")
        FAILED.append(f"{name}: {detail}")

def jload(fn):
    with open(os.path.join(OUT, fn)) as f:
        return json.load(f)

# ═══════════════════════════════════════════
print("\n=== Baseline (R1) ===")
r1 = jload("round_001_results.json")
s = r1["scenarios"]
check("R1 SE no-ISRU = 189yr", s["space_elevator_only"]["total_years"] == 189)
check("R1 Rocket no-ISRU = 801yr", s["rocket_only"]["total_years"] == 801)
check("R1 Hybrid 50% = 401yr", s["hybrid_50pct"]["total_years"] == 401)
check("R1 SE cost = $24T", s["space_elevator_only"]["total_cost_usd"] == 24e12)
check("R1 Rocket cost = $200T", s["rocket_only"]["total_cost_usd"] == 200e12)

# ═══════════════════════════════════════════
print("\n=== ISRU (R2) ===")
r2m = jload("round_002_isru_moderate.json")
check("R2 ISRU 70%", r2m["isru_fraction"] == 0.70)
check("R2 Earth mass = 30Mt", r2m["earth_mass_tons"] == 30e6)

# ═══════════════════════════════════════════
print("\n=== NPV (R4) ===")
r4 = jload("round_004_npv_moderate.json")
check("R4 SE NPV ≈ $3.52T", abs(r4["space_elevator_only"]["npv_total_usd"] - 3.524e12) < 0.01e12)
check("R4 Rocket NPV ≈ $8.45T", abs(r4["rocket_only"]["npv_total_usd"] - 8.451e12) < 0.01e12)

# ═══════════════════════════════════════════
print("\n=== Launch Site Physics (R11) ===")
r11 = jload("round_011_results.json")
cmp = r11["campaign_optimization"]["sweep_1_to_10_sites"]
r11_10 = [c for c in cmp if c["n_sites"] == 10][0]
check("R11 Rocket 10-site = 603yr", abs(r11_10["campaign_years"] - 603) <= 2)
check("R11 Rocket cost ≈ $55.23T", abs(r11_10["total_cost_usd"] - 55.23e12) < 0.1e12)
check("R11 Rocket launches ≈ 221K", abs(r11_10["total_launches"] - 220935) < 500)

ic = r11["isru_comparison"]
check("R11 ISRU no_isru rocket = 2006yr", abs(ic["no_isru"]["full_10_site_years"] - 2006) <= 5)
check("R11 ISRU conservative rocket = 994yr", abs(ic["conservative"]["full_10_site_years"] - 994) <= 5)
check("R11 ISRU moderate rocket = 603yr", abs(ic["moderate"]["full_10_site_years"] - 603) <= 2)
check("R11 ISRU aggressive rocket = 332yr", abs(ic["aggressive"]["full_10_site_years"] - 332) <= 2)

# ═══════════════════════════════════════════
print("\n=== Water & Environment (R6) ===")
r6 = jload("round_006_combined_models.json")
w = r6["water"]
check("R6 Water makeup (ISS) = 182,500 t/yr",
      abs(w["annual_requirement_tons"] - 182500) < 1)
check("R6 Earth-sourced = 73,000 t/yr",
      abs(w["earth_transport_tons_per_year"] - 73000) < 1)
check("R6 Water cost = $17.5B/yr",
      abs(w["elevator_cost_per_year_usd"] - 17.52e9) < 0.1e9)
# Recycling scenarios
rc = w["recycling_comparison"]
check("R6 Water low-recycling = 547,500 t/yr",
      abs(rc["low_recycling"]["annual_requirement_tons"] - 547500) < 100)
check("R6 Water advanced = 54,750 t/yr",
      abs(rc["advanced"]["annual_requirement_tons"] - 54750) < 100)

env = r6["environmental"]
check("R6 SE CO2 = 1.5 Mt", env["space_elevator_only"]["co2_million_tons"] == 1.5)
check("R6 Rocket CO2 ≈ 243 Mt", abs(env["rocket_only"]["co2_million_tons"] - 243) < 25)

# ═══════════════════════════════════════════
print("\n=== Hybrid Under Imperfect Ops (R17) ===")
r17 = jload("round_017_results.json")
for sc in ["perfect", "moderate", "challenging"]:
    pf = r17[sc].get("pareto_frontier_fractions", [])
    check(f"R17 {sc}: Pareto = [100%]", pf == [1.0], f"got {pf}")
    ratio = r17[sc].get("se_rocket_throughput_ratio", 0)
    check(f"R17 {sc}: SE advantage > 10x", ratio > 10, f"got {ratio}x")

# ═══════════════════════════════════════════
print("\n=== Water Transport (R18) ===")
r18 = jload("round_018_results.json")
check("R18 Earth water = 73,000 t/yr", r18["water_demand"]["earth_sourced_tons_per_year"] == 73000)
check("R18 Annual cost = $17.52B",
      abs(r18["transport_strategies"][0]["annual_transport_cost_usd"] - 17.52e9) < 0.1e9)

# ═══════════════════════════════════════════
print("\n=== Scoreboard ===")
sb = jload("scoreboard.json")
check("Scoreboard round = 17", sb["round"] == 17)
check("No blocking issues", len(sb.get("blocking_issues", [])) == 0)
check("All checks passed", sb["verification"]["all_passed"])

# ═══════════════════════════════════════════
print(f"\n{'='*50}")
print(f"Verification: {PASSED}/{CHECKED} passed")
if FAILED:
    print(f"FAILURES ({len(FAILED)}):")
    for f in FAILED:
        print(f"  ❌ {f}")
    sys.exit(1)
else:
    print("✅ ALL PASSED")
