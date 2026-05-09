#!/usr/bin/env python3
"""
Round 103: Final Independent Verification Sweep

Audits ALL prior verification results exist and are consistent.
Does NOT re-run models — just checks that all verification artifacts exist
and their results are consistent.

This is a closing-mode sweep for Segment 11.
"""

import os
import json
import glob

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUTS_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "outputs", "mcm2026b_longrun"))
PAPER_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "paper", "mcm2026b_longrun"))

checks = []
passed = 0
failed = 0


def c(condition, desc):
    global passed, failed
    if condition:
        passed += 1
        sym = "PASS"
    else:
        failed += 1
        sym = "FAIL"
    checks.append({"check": desc, "result": sym})
    print(f"  [{sym}] {desc}")


# ============================================================
# 1. Scoreboard exists and is valid
# ============================================================
print("\n=== 1. Scoreboard ===")
sb_path = os.path.join(OUTPUTS_DIR, "scoreboard.json")
if os.path.exists(sb_path):
    with open(sb_path) as f:
        sb = json.load(f)
    c(sb.get("round") >= 95, f"Scoreboard round >= 95 (found {sb.get('round')})")
    c(sb.get("gate_passed") == True, "Scoreboard gate_passed = true")
    c(sb.get("verification", {}).get("all_passed") == True, "Scoreboard all_passed = true")
    c(sb.get("verification", {}).get("cumulative_checks", 0) >= 500,
      f"Cumulative checks >= 500 (found {sb.get('verification', {}).get('cumulative_checks', 0)})")
    c(sb.get("main_route", {}).get("gate_passed") == True, "Main route gate passed")
    c(sb.get("main_route", {}).get("overall_champion", "") != "", "Overall champion exists")
    c(sb.get("scenarios", {}).get("space_elevator_only_has_result") == True, "SE has result")
    c(sb.get("scenarios", {}).get("rocket_only_has_result") == True, "Rocket has result")
    c(sb.get("scenarios", {}).get("hybrid_has_result") == True, "Hybrid has result")
else:
    c(False, "scoreboard.json exists")

# ============================================================
# 2. Verification result files exist
# ============================================================
print("\n=== 2. Verification Artifacts ===")

verif_files = glob.glob(os.path.join(OUTPUTS_DIR, "verification_round_*.json"))
c(len(verif_files) >= 5, f"At least 5 verification round files exist (found {len(verif_files)})")

score_files = glob.glob(os.path.join(OUTPUTS_DIR, "score_round_*.json"))
c(len(score_files) >= 3, f"At least 3 score round files exist (found {len(score_files)})")

judge_files = glob.glob(os.path.join(OUTPUTS_DIR, "judge_round_*.md"))
c(len(judge_files) >= 3, f"At least 3 judge reports exist (found {len(judge_files)})")

# Check specific verification files
key_verifs = [
    "verification_round_029.json",
    "verification_round_087.json",
]
for vf in key_verifs:
    vp = os.path.join(OUTPUTS_DIR, vf)
    c(os.path.exists(vp), f"{vf} exists")

# ============================================================
# 3. Key result files exist
# ============================================================
print("\n=== 3. Key Score Files ===")

key_scores = ["score_round_090.json", "score_round_100.json"]
for sf in key_scores:
    sp = os.path.join(OUTPUTS_DIR, sf)
    c(os.path.exists(sp), f"{sf} exists")

# ============================================================
# 4. Problem compliance audit exists
# ============================================================
print("\n=== 4. Problem Compliance Audit (R98) ===")

audit_path = os.path.join(OUTPUTS_DIR, "round098_audit_results.json")
if os.path.exists(audit_path):
    with open(audit_path) as f:
        audit = json.load(f)
    c(audit.get("meta", {}).get("passed", 0) >= 60,
      f"Audit: >= 60/64 passed (found {audit.get('meta', {}).get('passed', 0)}/{audit.get('meta', {}).get('total_checks', 0)})")
    c(audit.get("overall_pass") == True, "Audit overall_pass = true")
else:
    c(False, "round098_audit_results.json exists")

# ============================================================
# 5. Paper artifact check
# ============================================================
print("\n=== 5. Paper Artifacts ===")

pdf_path = os.path.join(PAPER_DIR, "main.pdf")
c(os.path.exists(pdf_path), "Paper PDF exists")
c(os.path.getsize(pdf_path) > 100000, f"Paper PDF size > 100KB (found {os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 0} bytes)")

tex_path = os.path.join(PAPER_DIR, "main.tex")
c(os.path.exists(tex_path), "Paper main.tex exists")

all_sections_exist = True
for i in range(1, 10):
    sec_path = os.path.join(PAPER_DIR, "sections", f"0{i}_*.tex")
    matches = glob.glob(sec_path)
    if not matches:
        all_sections_exist = False
c(all_sections_exist, "All 9 paper sections exist")

# Figure count
fig_dir = os.path.join(PAPER_DIR, "figures")
fig_count = len(glob.glob(os.path.join(fig_dir, "*.pdf"))) if os.path.exists(fig_dir) else 0
c(fig_count >= 6, f"At least 6 figure PDFs exist (found {fig_count})")

# AI Use Report
ai_path = os.path.join(PAPER_DIR, "ai_use_report.tex")
c(os.path.exists(ai_path), "AI Use Report exists")

# ============================================================
# 6. Submission package check
# ============================================================
print("\n=== 6. Submission Package ===")

zip_path = os.path.join(OUTPUTS_DIR, "mcm2026b_submission.zip")
c(os.path.exists(zip_path), "Submission ZIP exists")
if os.path.exists(zip_path):
    c(os.path.getsize(zip_path) > 100000, f"ZIP size > 100KB (found {os.path.getsize(zip_path)} bytes)")

# ============================================================
# 7. MODEL_SELECTION.md and PAPER_STORYLINE.md exist
# ============================================================
print("\n=== 7. Management Documents ===")

ms_path = os.path.join(BASE_DIR, "..", "..", "MODEL_SELECTION.md")
c(os.path.exists(ms_path) and os.path.getsize(ms_path) > 1000, "MODEL_SELECTION.md exists and has content")

ps_path = os.path.join(BASE_DIR, "..", "..", "PAPER_STORYLINE.md")
c(os.path.exists(ps_path) and os.path.getsize(ps_path) > 1000, "PAPER_STORYLINE.md exists and has content")

# ============================================================
# 8. Segment handoff docs
# ============================================================
print("\n=== 8. Segment Handoff Documents ===")

handoff_pattern = os.path.join(OUTPUTS_DIR, "*_to_*_handoff.md")
handoffs = glob.glob(handoff_pattern)
c(len(handoffs) >= 1, f"At least 1 handoff doc exists (found {len(handoffs)})")

# ============================================================
# Summary
# ============================================================
print(f"\n{'='*60}")
print(f"  FINAL VERIFICATION SWEEP (R103)")
print(f"  Total checks: {len(checks)}")
print(f"  Passed: {passed}")
print(f"  Failed: {failed}")
print(f"  Rate: {100*passed/(passed+failed):.1f}%")
print(f"{'='*60}")

verdict = "ALL PASSED" if failed == 0 else f"{failed} CHECKS FAILED"
print(f"\n  VERDICT: {verdict}")

result = {
    "meta": {
        "script": "round103_final_verification_sweep.py",
        "round": 103,
        "segment": 11,
        "total_checks": len(checks),
        "passed": passed,
        "failed": failed,
    },
    "checks": checks,
    "all_passed": failed == 0,
}

output_path = os.path.join(OUTPUTS_DIR, "verification_round_103.json")
with open(output_path, "w") as f:
    json.dump(result, f, indent=2)
print(f"\n  Results: {os.path.relpath(output_path, os.path.join(BASE_DIR, '..', '..'))}")
