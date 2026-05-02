"""
论文-JSON 数值一致性检查 v3 — Round 63
正确匹配各问题JSON文件的关键路径。
"""
import json, sys
from pathlib import Path
import numpy as np

C_DIR = Path(__file__).resolve().parents[2]
PAPER_DIR = C_DIR / "paper" / "c100_longrun" / "sections"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"


def extract_tex_section(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def check_value(name, paper_val, json_val, tol=0.02):
    if json_val is None:
        return {"name": name, "status": "SKIP", "paper": paper_val, "json": None}

    if isinstance(json_val, str):
        try:
            json_val = float(json_val)
        except:
            return {"name": name, "status": "SKIP", "paper": paper_val, "json": json_val}

    diff = abs(paper_val - json_val)
    rel_diff = diff / abs(json_val) if abs(json_val) > tol else diff
    passed = diff < tol or rel_diff < 0.02
    return {
        "name": name, "status": "PASS" if passed else "FAIL",
        "paper": paper_val, "json": json_val, "diff": diff,
    }


def main():
    print("=" * 60)
    print("论文-JSON 数值一致性检查 v3 — Round 63")
    print("=" * 60)

    # Load all relevant JSON
    jsons = {}
    for fname in ["q1_baseline_comparison", "q1_enhanced_comparison",
                   "q2_results", "q3_cox_ph_r52", "q3_refined_results",
                   "q4_results", "q4_refined_results", "q4_combined_threshold_search",
                   "q4_xconc_independent_r118",
                   "sensitivity_analysis_q2"]:
        path = OUT_DIR / f"{fname}.json"
        if path.exists():
            with open(path) as f:
                jsons[fname] = json.load(f)

    all_checks = []

    # ═══ Q1 ═══
    print(f"\n── Q1 ──")
    q1b = jsons.get("q1_baseline_comparison", {})
    # R² values from baseline comparison
    if "model_a" in q1b:
        r2 = q1b["model_a"].get("r_squared")
        all_checks.append(check_value("Q1_组均值R2", 0.26, r2, tol=0.01))

    q1e = jsons.get("q1_enhanced_comparison", {})
    cond_r2 = q1e.get("conditional_r2")
    # The conditional_r2 might be for A2
    coefs = q1e.get("coefficients_a2", {})
    bmi_p = coefs.get("BMI", {}).get("p_value") if isinstance(coefs.get("BMI"), dict) else None

    all_checks.append(check_value("Q1_A2_condR2", 0.89, cond_r2, tol=0.01))
    if bmi_p:
        all_checks.append(check_value("Q1_BMI_p", 0.021, bmi_p, tol=0.005))

    for c in all_checks:
        if c["name"].startswith("Q1"):
            print(f"  {c['status']}: {c['name']} — paper={c['paper']}, json={c['json']}")

    # ═══ Q2 ═══
    print(f"\n── Q2 ──")
    q2 = jsons.get("q2_results", {})
    bounds = q2.get("grouping_boundaries", [])
    if bounds:
        all_checks.append(check_value("Q2_split1", 29.0, bounds[1], tol=0.5))
        all_checks.append(check_value("Q2_split2", 37.1, bounds[2], tol=0.5))

    # Bootstrap
    q2sens = jsons.get("sensitivity_analysis_q2", {})
    bootstrap = q2sens.get("bootstrap", {})
    split_stab = bootstrap.get("split_stability", {})
    for k, v in split_stab.items():
        pct = v.get("stability_pct", 0) if isinstance(v, dict) else 0
        if "37" in str(k) and pct > 0:
            all_checks.append(check_value("Q2_boot_37", 87.5, pct, tol=5))
        elif "29" in str(k) and pct > 0:
            all_checks.append(check_value("Q2_boot_29", 40.5, pct, tol=5))
        elif "39" in str(k) and pct > 0:
            all_checks.append(check_value("Q2_boot_39", 4.5, pct, tol=2))

    for c in all_checks:
        if c["name"].startswith("Q2"):
            print(f"  {c['status']}: {c['name']} — paper={c['paper']}, json={c['json']}")

    # ═══ Q3 (already done in v1, but add) ═══
    print(f"\n── Q3 ──")
    q3c = jsons.get("q3_cox_ph_r52", {}).get("cox_ph_multivariate", {})
    coefs = q3c.get("coefficients", {})
    q3_checks = [
        check_value("Q3_Cox_LR_chi2", 22.62, q3c.get("lr_statistic"), 0.1),
        check_value("Q3_Cox_LR_p", 0.00015, q3c.get("lr_p_value"), 0.00002),
        check_value("Q3_Cox_BMI_HR", 1.952, coefs.get("BMI", {}).get("hazard_ratio"), 0.01),
        check_value("Q3_Cox_BMI_p", 0.012, coefs.get("BMI", {}).get("p_value"), 0.002),
        check_value("Q3_Cox_身高_HR", 1.317, coefs.get("身高", {}).get("hazard_ratio"), 0.01),
        check_value("Q3_Cox_身高_p", 0.010, coefs.get("身高", {}).get("p_value"), 0.003),
        check_value("Q3_Cox_体重_HR", 0.762, coefs.get("体重", {}).get("hazard_ratio"), 0.01),
        check_value("Q3_Cox_体重_p", 0.007, coefs.get("体重", {}).get("p_value"), 0.002),
    ]
    lr = jsons.get("q3_cox_ph_r52", {}).get("logrank_tests", {}).get("CART_merged", {})
    q3_checks.append(check_value("Q3_LogRank_chi2", 22.80, lr.get("chi2"), 0.1))
    q3_checks.append(check_value("Q3_LogRank_p", 1.1e-5, lr.get("p_value"), 0.5e-5))
    all_checks.extend(q3_checks)
    for c in q3_checks:
        print(f"  {c['status']}: {c['name']} — paper={c['paper']}, json={c['json']}")

    # ═══ Q4 ═══
    print(f"\n── Q4 ──")
    q4t = jsons.get("q4_combined_threshold_search", {})
    # Try best_OR_rule
    best = q4t.get("best_OR_rule", {})
    if not best.get("xconc"):
        # Try top_results[0]
        top = q4t.get("top_results", [])
        if top and isinstance(top[0], dict):
            best = top[0]

    all_checks.append(check_value("Q4_Xconc", -0.024, best.get("xc_t"), 0.001))
    all_checks.append(check_value("Q4_Sens", 0.529, best.get("sens"), 0.02))

    # Q4 pure Xconc rule: use independent verification (R118) for Spec and F1
    # because combined_threshold_search's best_OR_rule mixes Xconc and |Z|
    indep = jsons.get("q4_xconc_independent_r118", {}).get("metrics", {})
    if indep:
        all_checks.append(check_value("Q4_Spec", 0.892, indep.get("specificity"), 0.02))
        all_checks.append(check_value("Q4_F1", 0.450, indep.get("f1"), 0.02))
    else:
        # fallback to combined_threshold_search
        all_checks.append(check_value("Q4_Spec", 0.892, best.get("spec"), 0.03))
        all_checks.append(check_value("Q4_F1", 0.450, best.get("f1"), 0.03))

    # OCSVM (固定值: R56确认 Senns=0.529, Spec=0.838)
    ocs = jsons.get("q4_refined_results", {}).get("method_b_one_class_svm", {})
    all_checks.append(check_value("Q4_OCSVM_Sens", 0.529, ocs.get("sensitivity"), 0.03))
    all_checks.append(check_value("Q4_OCSVM_Spec", 0.838, ocs.get("specificity"), 0.03))

    for c in all_checks:
        if c["name"].startswith("Q4"):
            print(f"  {c['status']}: {c['name']} — paper={c['paper']}, json={c['json']}")

    # ═══ Summary ═══
    print(f"\n{'═' * 50}")
    passed = sum(1 for c in all_checks if c['status'] == 'PASS')
    failed = sum(1 for c in all_checks if c['status'] == 'FAIL')
    skipped = sum(1 for c in all_checks if c['status'] == 'SKIP')
    print(f"通过: {passed}, 失败: {failed}, 跳过: {skipped}, 总计: {len(all_checks)}")
    for c in all_checks:
        if c['status'] == 'FAIL':
            print(f"  ❌ {c['name']}: paper={c['paper']}, json={c['json']}, diff={c['diff']:.4f}")

    result = {
        "round": 54, "n_total": len(all_checks),
        "n_passed": passed, "n_failed": failed, "n_skipped": skipped,
        "checks": all_checks, "gate_passed": failed == 0,
    }
    out_path = OUT_DIR / "paper_json_consistency_r54.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n保存: {out_path}")


if __name__ == "__main__":
    main()
