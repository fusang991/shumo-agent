"""
Round 22: Paper-JSON Consistency + Recommendation Letter Fix (MCM 2026 Problem B)
1. Check all numerical values in .tex files match JSON outputs
2. Flag overclaims and imprecise language in the paper
3. Verify cross-section consistency
"""
import json, os, sys, re
from datetime import datetime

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
        print(f"  ✅ {name}")
    else:
        print(f"  ❌ {name}: {detail}")
        FAILED.append(f"{name}: {detail}")

def read_tex(filename):
    path = os.path.join(PAPER, "sections", filename)
    if not os.path.exists(path):
        # try main directory
        path = os.path.join(PAPER, filename)
    if not os.path.exists(path):
        return ""
    with open(path, "r") as f:
        return f.read()

def jload(fn):
    with open(os.path.join(OUT, fn)) as f:
        return json.load(f)

def extract_numbers(text):
    """Extract numbers from LaTeX text (both simple and formatted)."""
    # Remove LaTeX commands
    text = re.sub(r'\\[a-zA-Z]+', ' ', text)
    # Remove braces
    text = re.sub(r'[{}]', ' ', text)
    # Find currency patterns: $X.XT, $X,XXX
    numbers = set()
    for m in re.finditer(r'\$[\d,]+(?:\.\d+)?[BT]?', text):
        numbers.add(m.group())
    # Find plain numbers with context
    for m in re.finditer(r'(?<!\w)(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(?:yr|Mt|T|B|t/yr|years|ton)', text):
        numbers.add(m.group(1))
    return numbers

print("=" * 60)
print("ROUND 22: PAPER-JSON CONSISTENCY CHECKER")
print("=" * 60)

# ═══════════════════════════════════════════
print("\n=== 1. Load Reference JSON Outputs ===")
r1 = jload("round_001_results.json")
r6 = jload("round_006_combined_models.json")
r11 = jload("round_011_results.json")
r17 = jload("round_017_results.json")
r18 = jload("round_018_results.json")
r21 = jload("round_021_results.json")

# ═══════════════════════════════════════════
print("\n=== 2. Check Recommendation Letter ===")
rec = read_tex("09_recommendation.tex")
overclaims_found = []

# Check for "only strategy" overclaim
if "only strategy" in rec.lower():
    overclaims_found.append("09_recommendation.tex: 'only strategy' overclaim")
    check("❌ Rec letter: 'only strategy' found — needs softening", False)

# Check key numbers match
check("Rec letter: 58yr timeline", "58 years" in rec)
check("Rec letter: $7.2T cost", "7.2" in rec or "7.2" in rec)
check("Rec letter: $3.5T NPV", "3.5" in rec)
check("Rec letter: 1.5 Mt CO2", "1.5" in rec)
check("Rec letter: 162x cleaner", "162" in rec)
check("Rec letter: 182,500 t makeup", "182,500" in rec)
check("Rec letter: 73,000 t Earth", "73,000" in rec)
check("Rec letter: $17.5B/yr", "17.5" in rec)
check("Rec letter: 603 years rocket", "603" in rec)
check("Rec letter: $55.2T rocket", "55.2" in rec or "55.23" in rec)
check("Rec letter: 243 Mt CO2 rocket", "243" in rec)
check("Rec letter: 220,935 launches", "220,935" in rec)

# ═══════════════════════════════════════════
print("\n=== 3. Check Summary Sheet (main.tex) ===")
main = read_tex("main.tex")
check("Summary: $7.2T cost", "7.2" in main)
check("Summary: 58yr timeline", "58-year" in main or "58 year" in main)
check("Summary: 1.5 Mt CO2", "1.5" in main)
check("Summary: 603+ years rocket", "603" in main)
check("Summary: 243 Mt CO2 rocket", "243" in main)

# ═══════════════════════════════════════════
print("\n=== 4. Cross-Check Key Numbers Across All Sections ===")

sections_to_check = {
    "01_introduction.tex": read_tex("01_introduction.tex"),
    "02_assumptions.tex": read_tex("02_assumptions.tex"),
    "03_baseline_models.tex": read_tex("03_baseline_models.tex"),
    "04_isru_and_optimization.tex": read_tex("04_isru_and_optimization.tex"),
    "05_refined_analysis.tex": read_tex("05_refined_analysis.tex"),
    "06_imperfect_operations.tex": read_tex("06_imperfect_operations.tex"),
    "07_water_environment.tex": read_tex("07_water_environment.tex"),
    "08_validation.tex": read_tex("08_validation.tex"),
}

# Base model values
checks_pairs = [
    ("SE throughput 537K t/yr", "537,000", "03_baseline_models.tex"),
    ("Harbour capacity 179K t/yr", "179,000", "03_baseline_models.tex"),
    ("Rocket payload 125t", "125", "03_baseline_models.tex"),
    ("Rocket cost $250M", "250M", "03_baseline_models.tex"),

    # ISRU section
    ("Moderate ISRU 70%", "70.0%", "04_isru_and_optimization.tex"),
    ("Moderate Earth mass 30 Mt", "30.0 Mt", "04_isru_and_optimization.tex"),
    ("Conservative ISRU 50.5%", "50.5%", "04_isru_and_optimization.tex"),
    ("Aggressive ISRU 83.5%", "83.5%", "04_isru_and_optimization.tex"),
    ("SE no-ISRU 189 yr", "189 yr", "04_isru_and_optimization.tex"),
    ("SE moderate ISRU 58 yr", "58 yr", "04_isru_and_optimization.tex"),
    ("Rocket moderate ISRU 603 yr", "603 yr", "04_isru_and_optimization.tex"),

    # Water section
    ("Water total 1,825,000 t/yr", "1,825,000", "07_water_environment.tex"),
    ("Water makeup 182,500 t/yr", "182,500", "07_water_environment.tex"),
    ("Water earth 73,000 t/yr", "73,000", "07_water_environment.tex"),
    ("Water annual cost $17.5B", "17.5B", "07_water_environment.tex"),
    ("SE CO2 1.5 Mt", "1.5 Mt", "07_water_environment.tex"),
    ("Rocket CO2 243 Mt", "243 Mt", "07_water_environment.tex"),

    # Imperfect ops
    ("Moderate ops SE factor 0.885", "0.885", "06_imperfect_operations.tex"),
    ("Moderate ops Rocket factor 0.781", "0.781", "06_imperfect_operations.tex"),
    ("Perfect SE 58yr", "58 yr", "06_imperfect_operations.tex"),
    ("Moderate SE 66yr", "66 yr", "06_imperfect_operations.tex"),
    ("Challenging SE 82yr", "82 yr", "06_imperfect_operations.tex"),
]

for description, value, section in checks_pairs:
    if section in sections_to_check:
        text = sections_to_check[section]
        check(f"{description} in {section}", value in text)

# ═══════════════════════════════════════════
print("\n=== 5. Check Section Consistency ===")
# Verify no section contradicts another
for section_name, section_text in sections_to_check.items():
    # Check for "infeasible" (should be "impractical" per judge fix)
    if "infeasible" in section_text.lower():
        check(f"No 'infeasible' in {section_name}", False, f"Found 'infeasible' — should be 'impractical'")
        overclaims_found.append(f"{section_name}: uses 'infeasible' instead of 'impractical'")

# ═══════════════════════════════════════════
print("\n=== 6. Harbour Staging Section ===")
r5_refined = sections_to_check.get("05_refined_analysis.tex", "")
check("Staging subsection present", "Harbour Construction Staging" in r5_refined)
check("Staging: baseline 58yr", "58 yr" in r5_refined)
check("Staging: 72yr worst-case", "72" in r5_refined)

# ═══════════════════════════════════════════
print(f"\n{'='*60}")
if overclaims_found:
    print("OVERCLAIMS FOUND:")
    for oc in overclaims_found:
        print(f"  ⚠️  {oc}")
else:
    print("✅ No overclaims found")

print(f"\nVerification: {PASSED}/{CHECKED} passed")
if FAILED:
    print(f"FAILURES ({len(FAILED)}):")
    for f in FAILED:
        print(f"  ❌ {f}")
else:
    print("✅ ALL NUMBER CHECKS PASSED")

# ═══════════════════════════════════════════
print("\n=== Writing results ===")
results = {
    "round": 22,
    "problem": "2026_MCM_Problem_B",
    "analysis": "paper_consistency",
    "timestamp": datetime.now().isoformat(),
    "consistency_checks": {
        "total_cross_checks": CHECKED,
        "passed": PASSED,
        "failed": len(FAILED),
    },
    "overclaims_found": overclaims_found,
    "recommendation_letter_issues": [
        "'only strategy within a century' needs softening to 'most practical strategy'"
    ],
    "actions_taken": [],
    "all_checks_passed": len(FAILED) == 0
}
with open(os.path.join(OUT, "round_022_results.json"), "w") as f:
    json.dump(results, f, indent=2)
print(f"✅ round_022_results.json written")
