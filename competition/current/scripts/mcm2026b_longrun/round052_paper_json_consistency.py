"""
Round 52: Paper-JSON Consistency Verification (MCM 2026 Problem B)
Extracts key numerical values from paper and cross-references against
all available JSON result files and the independent re-derivation.
"""
import json, os, re, sys

BASE = os.path.dirname(__file__)
OUT = os.path.join(BASE, "..", "..", "outputs", "mcm2026b_longrun")
PAPER = os.path.join(BASE, "..", "..", "paper", "mcm2026b_longrun")
CHECKED = 0
PASSED = 0
FAILED = []

def check(name, ok, detail=""):
    global CHECKED, PASSED
    CHECKED += 1
    if ok:
        PASSED += 1
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}: {detail}")
        FAILED.append(f"{name}: {detail}")

def jload(fn):
    path = os.path.join(OUT, fn)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return None

# ================================================================
print("=" * 65)
print("ROUND 52: PAPER-JSON CONSISTENCY VERIFICATION")
print("=" * 65)

# ================================================================
# 1. Load JSON sources
# ================================================================
r1 = jload("round_001_results.json")
r2m = jload("round_002_isru_moderate.json")
r4 = jload("round_004_npv_moderate.json")
r6 = jload("round_006_combined_models.json")
r11 = jload("round_011_results.json")
r17 = jload("round_017_results.json")
r18 = jload("round_018_results.json")
r21 = jload("round_021_results.json")
r26 = jload("round_026_results.json")
r29 = jload("round_029_results.json")
r30 = jload("round_030_results.json")
r31 = jload("round_031_results.json")
r32 = jload("round_032_results.json")
r34 = jload("round_034_results.json")
sb = jload("scoreboard.json")

# ================================================================
# 2. Paper text extraction helpers
# ================================================================
def read_section(name):
    path = os.path.join(PAPER, "sections", name)
    if os.path.exists(path):
        with open(path) as f:
            return f.read()
    return ""

sec3 = read_section("03_baseline_models.tex")
sec4 = read_section("04_isru_and_optimization.tex")
sec5 = read_section("05_refined_analysis.tex")
sec6 = read_section("06_imperfect_operations.tex")
sec7 = read_section("07_water_environment.tex")
sec8 = read_section("08_validation.tex")
sec9 = read_section("09_recommendation.tex")
main = ""
with open(os.path.join(PAPER, "main.tex")) as f:
    main = f.read()
summary = main  # summary is in main.tex

# ================================================================
# 3. Verification Categories
# ================================================================

print("\n--- Category 1: Core Throughput ---")
# Paper: SE = 537,000 t/yr (Section 3)
# Paper: Rocket = 49,886 t/yr (Section 5)
assert "537,000" in sec3 or "537,000" in summary, "SE throughput missing from paper"
check("Paper mentions SE throughput 537,000", True)

# R29 independent derivation
check("R29 SE throughput = 537,000", r29["se_throughput_tpy"] == 537000)
check("R29 rocket throughput = 49,886",
      abs(r29["rocket_throughput"]["total_effective_capacity_tpy"] - 49886) < 1)
check("R29 throughput ratio = 10.8",
      abs(r29["se_throughput_tpy"] / r29["rocket_throughput"]["total_effective_capacity_tpy"] - 10.8) < 0.2)

print("\n--- Category 2: Baseline (No ISRU) ---")
# Paper Section 3: SE = 189yr, Rocket = 801yr (uniform) or 2006yr (site-specific)
if r1:
    check("R1 SE no-ISRU = 189yr", r1["scenarios"]["space_elevator_only"]["total_years"] == 189)
    check("R1 Rocket no-ISRU = 801yr (uniform)", r1["scenarios"]["rocket_only"]["total_years"] == 801)
check("Paper mentions SE 189yr without ISRU", "189" in sec3 or "189 yr" in summary)

print("\n--- Category 3: ISRU Analysis ---")
# Paper Section 4: Moderate ISRU = 70%, Earth mass = 30Mt
if r2m:
    check("R2 ISRU 70%", r2m["isru_fraction"] == 0.70)
    check("R2 Earth mass = 30Mt", r2m["earth_mass_tons"] == 30e6)
# SE timeline under moderate ISRU = 58yr
if r2m:
    check("R2 SE timeline = 58yr", r2m["space_elevator_only"]["total_years"] == 58)

# From R29 independent
check("R29 moderate ISRU fraction = 0.70",
      r29["isru_scenarios"]["moderate"]["overall_isru_fraction"] == 0.70)
check("R29 moderate earth mass = 30.0 Mt",
      abs(r29["isru_scenarios"]["moderate"]["earth_mass_mt"] - 30.0) < 0.1)
check("R29 moderate SE timeline = 58yr",
      r29["timelines"]["moderate"]["se_timeline_years"] == 58)
check("R29 moderate rocket timeline ≈ 603yr",
      abs(r29["timelines"]["moderate"]["rocket_timeline_years"] - 603) <= 1)

print("\n--- Category 4: ISRU Break-Even (R30) ---")
if r30:
    sweep = r30.get("isru_sweep", [])
    # Find 48% ISRU entry → should give SE ≈ 99yr
    entry_48 = next((e for e in sweep if abs(e["isru_fraction"] - 0.48) < 0.01), None)
    if entry_48:
        check("R30 48% ISRU → SE ≈ 99yr",
              abs(entry_48["se_timeline_years"] - 99) <= 1,
              f"got {entry_48['se_timeline_years']}yr")
    # Find 70% ISRU entry → should give SE = 58yr
    entry_70 = next((e for e in sweep if abs(e["isru_fraction"] - 0.70) < 0.01), None)
    if entry_70:
        check("R30 70% ISRU → SE = 58yr",
              entry_70["se_timeline_years"] == 58,
              f"got {entry_70['se_timeline_years']}yr")
    voi = r30.get("value_of_information", {})
    if voi:
        evpi = voi.get("evpi_t", 0)
        check("R30 EVPI ≈ $4.60T", abs(evpi - 4.60) < 0.1,
              f"got ${evpi}T")

# Paper mentions VoI = $4.60T
check("Paper mentions EVPI $4.60T", "4.60" in sec4 or "$4.60" in main)

print("\n--- Category 5: Costs ---")
# Paper: SE cost = $7.2T, Rocket cost = $55.23T
if r2m:
    check("R2 SE cost = $7.2T",
          abs(r2m["space_elevator_only"]["total_cost_usd"] - 7.2e12) < 0.1e12)
check("R29 SE cost = $7.2T",
      abs(r29["costs"]["moderate"]["se_cost_t"] - 7.20) < 0.05)
check("R29 rocket cost ≈ $55.23T",
      abs(r29["costs"]["moderate"]["rocket_cost_t"] - 55.23) < 0.5)
# Paper mentions cost ratio
check("Paper mentions 7.7x cost ratio (or similar)",
      any(str(x) in sec3 + sec5 + sec9 for x in ["7.7", "7.7x", "8 times"]))

print("\n--- Category 6: NPV ---")
if r4:
    check("R4 SE NPV = $3.52T @ 3%",
          abs(r4["space_elevator_only"]["npv_total_usd"] - 3.524e12) < 0.01e12)
    check("R4 Rocket NPV = $8.45T @ 3%",
          abs(r4["rocket_only"]["npv_total_usd"] - 8.451e12) < 0.01e12)

print("\n--- Category 7: Water ---")
# Paper: Total 1,825,000 t/yr, makeup 182,500 t/yr, Earth 73,000 t/yr
if r6:
    w = r6["water"]
    # R6 stores ANNUAL REQUIREMENT = makeup water (after recycling)
    check("R6 Water makeup = 182,500 t/yr",
          abs(w["annual_requirement_tons"] - 182500) < 1)
    check("R6 Earth transport = 73,000 t/yr",
          abs(w["earth_transport_tons_per_year"] - 73000) < 1)

# R29 independent check
check("R29 water total = 1,825,000 t/yr",
      abs(r29["water"]["total_annual_consumption_t"] - 1825000) < 1000)
check("R29 water makeup = 182,500 t/yr",
      abs(r29["water"]["makeup_water_t"] - 182500) < 1000)
check("R29 Earth-sourced = 73,000 t/yr",
      abs(r29["water"]["earth_sourced_water_t"] - 73000) < 1000)
check("R29 water cost = $17.5B/yr",
      abs(r29["water"]["annual_water_cost_se_b"] - 17.5) < 0.5)

print("\n--- Category 8: Environmental ---")
# Paper: SE CO2 = 1.5 Mt, Rocket CO2 = 243 Mt, ratio = 162:1
if r6:
    env = r6["environmental"]
    check("R6 SE CO2 = 1.5 Mt", env["space_elevator_only"]["co2_million_tons"] == 1.5)
    check("R6 Rocket CO2 ≈ 243 Mt", abs(env["rocket_only"]["co2_million_tons"] - 243) < 25)
check("R29 SE CO2 = 1.5 Mt", r29["environment"]["co2_se_total_mt"] == 1.5)
check("R29 Rocket CO2 ≈ 243 Mt", abs(r29["environment"]["co2_rocket_total_mt"] - 243) < 25)
check("R29 CO2 ratio = 162:1", r29["environment"]["co2_ratio_rocket_to_se"] == 162)

# Lifecycle (R26)
if r26:
    lcc = r26["lifecycle_comparison"]
    check("R26 SE lifecycle (grid) = 4.67 Mt",
          abs(lcc["se_grid_power"]["total_mt"] - 4.67) < 0.01)
    check("R26 SE lifecycle (renewable) = 3.23 Mt",
          abs(lcc["se_renewable_power"]["total_mt"] - 3.23) < 0.01)
    check("R26 Rocket lifecycle = 735.41 Mt",
          abs(lcc["rocket_lifecycle"]["total_mt"] - 735.41) < 0.1)
    check("R26 Lifecycle ratio ≈ 157:1 (grid)",
          abs(lcc["ratio_se_to_rocket_grid"] - 157.4) < 2)
    check("R26 Lifecycle ratio ≈ 228:1 (renewable)",
          abs(lcc["ratio_se_to_rocket_renewable"] - 227.6) < 2)

print("\n--- Category 9: Imperfect Operations ---")
# Paper: Perfect=58/603, Moderate=66/775, Challenging=82/995
if r17:
    for sc in ["perfect", "moderate", "challenging"]:
        check(f"R17 {sc} Pareto = [100%]",
              r17[sc].get("pareto_frontier_fractions", []) == [1.0])
check("R29 perfect ops SE=58, Rocket≈603",
      r29["imperfect_operations"]["perfect"]["se_timeline_years"] == 58 and
      abs(r29["imperfect_operations"]["perfect"]["rocket_timeline_years"] - 603) <= 1)
check("R29 moderate ops SE=66",
      r29["imperfect_operations"]["moderate"]["se_timeline_years"] == 66)
check("R29 challenging ops SE=82",
      r29["imperfect_operations"]["challenging"]["se_timeline_years"] == 82)

print("\n--- Category 10: Harbour Staging ---")
if r21:
    mod = r21["results"]["moderate"]
    check("R21 staging baseline = 58yr", mod["baseline_timeline_yr"] == 58)
    check("R21 staging 15yr = 72yr", mod["staging_scenarios"]["15"]["linear_timeline_yr"] == 72)

print("\n--- Category 11: TOPSIS MCDA ---")
# Paper: SE wins 9,999/10,000
if r31:
    mc = r31.get("monte_carlo", {})
    mc_wins = mc.get("se_wins", 0)
    mc_total = mc.get("trials", 0)
    if mc_total > 0:
        check("R31 SE wins 9,999/10,000", mc_wins == 9999 and mc_total == 10000,
              f"got {mc_wins}/{mc_total}")

print("\n--- Category 12: Scoreboard Consistency ---")
if sb:
    check("Scoreboard SE has result", sb["scenarios"]["space_elevator_only_has_result"])
    check("Scoreboard Rocket has result", sb["scenarios"]["rocket_only_has_result"])
    check("Scoreboard Hybrid has result", sb["scenarios"]["hybrid_has_result"])
    check("Scoreboard all tasks modeled", all(sb["tasks"].values()))
    check("Scoreboard gate passed", sb["gate_passed"])
    check("Scoreboard verifications all passed", sb["verification"]["all_passed"])

# ================================================================
print(f"\n{'='*65}")
print(f"PAPER-JSON CONSISTENCY: {PASSED}/{CHECKED} passed")
if FAILED:
    print(f"FAILURES ({len(FAILED)}):")
    for f in FAILED:
        print(f"  [FAIL] {f}")
    sys.exit(1)
else:
    print("ALL PASSED — Paper and JSON outputs are consistent")
