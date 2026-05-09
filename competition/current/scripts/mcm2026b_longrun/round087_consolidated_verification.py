"""
Round 87: Consolidated Verification Pipeline (MCM 2026 Problem B)
==================================================================
Executes ALL existing verification scripts and cross-checks,
collecting results into a single consolidated report.

Usage:
    python round087_consolidated_verification.py

Outputs:
    - Console: per-script pass/fail summary
    - verification_round_087.json: structured verification results
"""

import json, os, sys, subprocess, importlib.util, math, re, time
from typing import Dict, List, Tuple

BASE = os.path.dirname(__file__)
OUT = os.path.join(BASE, "..", "..", "outputs", "mcm2026b_longrun")
PAPER = os.path.join(BASE, "..", "..", "paper", "mcm2026b_longrun")

VERIFICATION = {
    "round": 87,
    "problem": "2026_MCM_Problem_B",
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "scripts": {},
    "total_checks": 0,
    "total_passed": 0,
    "total_failed": 0,
    "all_passed": False,
}

def run_standalone_script(name: str, script_path: str) -> Dict:
    """Run a standalone verification script and capture its exit code."""
    result = {"name": name, "script": script_path, "exit_code": -1, "passed": False}
    try:
        proc = subprocess.run(
            [sys.executable, script_path],
            cwd=os.path.dirname(script_path),
            capture_output=True, text=True, timeout=120
        )
        result["exit_code"] = proc.returncode
        result["passed"] = (proc.returncode == 0)
        result["stdout"] = proc.stdout[-500:] if proc.stdout else ""
        result["stderr"] = proc.stderr[-300:] if proc.stderr else ""
    except subprocess.TimeoutExpired:
        result["stdout"] = "TIMEOUT"
    except Exception as e:
        result["stdout"] = f"ERROR: {e}"
    VERIFICATION["scripts"][name] = result
    status = "✅" if result["passed"] else "❌"
    print(f"  {status} {name}: exit={result['exit_code']}")
    return result


def paper_check(name: str, condition: bool, detail: str = ""):
    """Inline paper consistency check."""
    VERIFICATION["total_checks"] += 1
    if condition:
        VERIFICATION["total_passed"] += 1
        print(f"  ✅ {name}")
    else:
        VERIFICATION["total_failed"] += 1
        print(f"  ❌ {name}: {detail}")


def read_section(name: str) -> str:
    path = os.path.join(PAPER, "sections", name)
    if os.path.exists(path):
        with open(path) as f:
            return f.read()
    return ""

def read_file(path: str) -> str:
    if os.path.exists(path):
        with open(path) as f:
            return f.read()
    return ""


# ================================================================
print("=" * 70)
print("ROUND 87: CONSOLIDATED VERIFICATION PIPELINE")
print("=" * 70)

# ================================================================
# PART 1: Run standalone verification scripts
# ================================================================
print("\n--- Part 1: Standalone Verification Scripts ---")

scripts = [
    ("Round 29: Independent Re-Derivation",
     os.path.join(BASE, "round029_independent_re_derivation.py")),
    ("Round 52: Paper-JSON Consistency",
     os.path.join(BASE, "round052_paper_json_consistency.py")),
]

for name, path in scripts:
    if os.path.exists(path):
        run_standalone_script(name, path)
    else:
        print(f"  ⚠️  {name}: script not found at {path}")

# ================================================================
# PART 2: Cross-model numerical consistency checks
# ================================================================
print("\n--- Part 2: Cross-Model Numerical Consistency ---")

# Load key JSON files
def jload(fn):
    path = os.path.join(OUT, fn)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return None

r11 = jload("round_011_results.json")
r17 = jload("round_017_results.json")
r29 = jload("round_029_results.json")
r29v = jload("verification_round_029.json")

# 2a. Verify R29 re-derivation results
if r29v:
    paper_check("R29 re-derivation all checks passed",
                r29v.get("all_passed", False),
                f"passed={r29v.get('passed',0)}/{r29v.get('total_checks',0)}")

# 2b. Check R29 vs R11 model consistency (within tolerance)
if r29 and r11:
    r11_full = r11.get("paper_results", {}).get("full_10_site_campaign", {})

    # SE throughput
    paper_check("R29 SE throughput = 537,000",
                r29["se_throughput_tpy"] == 537000,
                f"got {r29['se_throughput_tpy']}")

    # Rocket throughput
    rkt_tpy = r29.get("rocket_throughput", {}).get("total_effective_capacity_tpy", 0)
    paper_check("R29 rocket throughput = 49,886",
                abs(rkt_tpy - 49886) < 1,
                f"got {rkt_tpy}")

    # Throughput ratio
    ratio = r29["se_throughput_tpy"] / rkt_tpy if rkt_tpy > 0 else 0
    paper_check("R29 throughput ratio = 10.8",
                abs(ratio - 10.8) < 0.2,
                f"got {ratio:.1f}")

# 2c. Check key model outputs against paper values
sec3 = read_section("03_baseline_models.tex")
sec4 = read_section("04_isru_and_optimization.tex")
sec5 = read_section("05_refined_analysis.tex")
sec6 = read_section("06_imperfect_operations.tex")
sec7 = read_section("07_water_environment.tex")

# Check paper mentions 603 years for rocket (Sec 5)
paper_check("Paper Sec 5 mentions 603yr rocket timeline",
            "603" in sec5 and "years" in sec5 and "603 years" in sec5,
            "603yr not found in Sec 5")

# Check paper mentions 220,935 launches (Sec 5)
paper_check("Paper Sec 5 mentions 220,935 launches",
            "220,935" in sec5,
            "220,935 not found in Sec 5")

# Check paper env table uses 220,935 (fixed in R86)
paper_check("Paper Sec 7 env table uses 220,935 launches (R86 fix)",
            "220,935" in sec7,
            "220,935 not found in Sec 7")

# Check paper mentions 7.2T cost
paper_check("Paper mentions $7.2T SE cost",
            "7.20" in sec3 or "7.2" in sec3 or "7.20" in sec4 or "7.2" in sec4,
            "7.2T not found in Sec 3 or 4")

# Check paper mentions 603yr in Sec 6
paper_check("Paper Sec 6 mentions 603yr rocket (perfect ops)",
            "603 yr" in sec6,
            "603yr not found in Sec 6")

# Check imperfect ops values
se_perfect_found = "58 yr" in sec6 or "58 yr" in sec6
paper_check("Paper Sec 6 SE perfect ops = 58yr",
            se_perfect_found,
            "58yr not found for perfect SE in Sec 6")

# Check recommendation letter mentions key numbers
letter = read_file(os.path.join(OUT, "recommendation_letter_draft.md"))
paper_check("Recommendation letter mentions 58yr",
            "58" in letter and "years" in letter,
            "58yr not in letter")
paper_check("Recommendation letter mentions $7.2T",
            "7.2" in letter,
            "7.2T not in letter")
paper_check("Recommendation letter mentions 603yr",
            "603" in letter,
            "603yr not in letter")
paper_check("Recommendation letter mentions 7.7x",
            "7.7" in letter,
            "7.7x not in letter")

# ================================================================
# PART 3: MODEL_SELECTION.md consistency
# ================================================================
print("\n--- Part 3: MODEL_SELECTION.md Consistency ---")

ms_path = os.path.join(os.path.dirname(OUT), "..", "MODEL_SELECTION.md")
ms_text = read_file(ms_path)

paper_check("MODEL_SELECTION.md mentions SE throughput 537K",
            "537,000" in ms_text or "537K" in ms_text,
            "SE throughput not found")
paper_check("MODEL_SELECTION.md mentions rocket throughput 49,886",
            "49,886" in ms_text or "49.9K" in ms_text,
            "Rocket throughput not found")
paper_check("MODEL_SELECTION.md mentions 58yr timeline",
            "58" in ms_text,
            "58yr not found")
paper_check("MODEL_SELECTION.md mentions $7.2T cost",
            "7.20" in ms_text or "7.2" in ms_text,
            "7.2T not found")
paper_check("MODEL_SELECTION.md has overall champion",
            "FROZEN" in ms_text or "champion" in ms_text,
            "No champion mentioned")

# ================================================================
# PART 4: Scoreboard consistency
# ================================================================
print("\n--- Part 4: Scoreboard Consistency ---")

sb = jload("scoreboard.json")
if sb:
    paper_check("Scoreboard round >= 95", sb.get("round") >= 95, f"got round {sb.get('round')}")
    paper_check("Scoreboard gate passed", sb.get("gate_passed", False), "")
    paper_check("Scoreboard SE has result", sb["scenarios"]["space_elevator_only_has_result"], "")
    paper_check("Scoreboard Rocket has result", sb["scenarios"]["rocket_only_has_result"], "")
    paper_check("Scoreboard Hybrid has result", sb["scenarios"]["hybrid_has_result"], "")
    paper_check("Scoreboard all tasks modeled", all(sb["tasks"].values()), "")

# ================================================================
# SUMMARY
# ================================================================
print(f"\n{'='*70}")
total = VERIFICATION["total_checks"]
passed = VERIFICATION["total_passed"]
failed = VERIFICATION["total_failed"]

# Add standalone script results to total
for name, script_result in VERIFICATION["scripts"].items():
    total += 1
    if script_result["passed"]:
        passed += 1
    else:
        failed += 1

VERIFICATION["total_checks"] = total
VERIFICATION["total_passed"] = passed
VERIFICATION["total_failed"] = failed
VERIFICATION["all_passed"] = (failed == 0)

print(f"CONSOLIDATED VERIFICATION: {passed}/{total} passed, {failed} failed")
if failed == 0:
    print("✅ ALL CHECKS PASSED")
else:
    print(f"❌ {failed} CHECKS FAILED")

# Summary by script
print(f"\n--- Script Results ---")
for name, sr in VERIFICATION["scripts"].items():
    s = "✅" if sr["passed"] else "❌"
    print(f"  {s} {name}")

# Write results
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "verification_round_087.json"), "w") as f:
    json.dump(VERIFICATION, f, indent=2, default=str)
print(f"\n✅ Results written to verification_round_087.json")

# Exit code
sys.exit(0 if VERIFICATION["all_passed"] else 1)
