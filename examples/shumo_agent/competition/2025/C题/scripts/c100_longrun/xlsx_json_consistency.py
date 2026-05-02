"""
xlsx-JSON 数值一致性检查 — Round 99
验证 xlsx 中的关键数值与源 JSON 匹配。
"""
import json, sys
from pathlib import Path

C_DIR = Path(__file__).resolve().parents[2]
OUT_DIR = C_DIR / "outputs" / "c100_longrun"

try:
    import openpyxl
except ImportError:
    print("需要 openpyxl: pip install openpyxl")
    sys.exit(1)

def main():
    print("=" * 60)
    print("xlsx-JSON 数值一致性检查 — Round 99")
    print("=" * 60)

    # Load xlsx
    xlsx_path = OUT_DIR / "c100_results.xlsx"
    wb = openpyxl.load_workbook(xlsx_path)

    # Load JSONs
    jsons = {}
    for fname in ["q1_enhanced_comparison", "q2_results", "q3_results",
                   "q4_results", "q4_refined_results"]:
        path = OUT_DIR / f"{fname}.json"
        if path.exists():
            with open(path) as f:
                jsons[fname] = json.load(f)

    checks = []

    # === Q1 sheet ===
    ws = wb["Q1_混合效应模型"]
    rows = list(ws.iter_rows(values_only=True))
    # Check conditional R²
    cond_r2_xlsx = None
    for r in rows:
        if r[0] and "条件 R²" in str(r[0]):
            cond_r2_xlsx = r[1]
            break
    cond_r2_json = jsons.get("q1_enhanced_comparison", {}).get("conditional_r2")
    if cond_r2_xlsx and cond_r2_json:
        diff = abs(float(cond_r2_xlsx) - float(cond_r2_json))
        status = "PASS" if diff < 0.01 else "FAIL"
        checks.append({"name": "Q1_condR2", "status": status, "xlsx": cond_r2_xlsx, "json": cond_r2_json, "diff": diff})
        print(f"  {status}: Q1_condR2 — xlsx={cond_r2_xlsx}, json={cond_r2_json}")

    # === Q2 sheet ===
    ws = wb["Q2_BMI分组"]
    rows = list(ws.iter_rows(values_only=True))
    # Check median values
    median_xlsx = [r[3] for r in rows[1:5] if r[3] is not None]
    q2_json = jsons.get("q2_results", {})
    bounds = q2_json.get("grouping_boundaries", [])
    print(f"\n── Q2 ──")
    print(f"  Q2 median values: {median_xlsx}")
    print(f"  Q2 bounds: {bounds}")

    # === Q4 sheet ===
    ws = wb["Q4_女胎异常判定"]
    rows = list(ws.iter_rows(values_only=True))
    print(f"\n── Q4 ──")
    for r in rows:
        if r[0] and "One-Class SVM" in str(r[0]):
            sens_xlsx, spec_xlsx = r[3], r[4]
            q4_json = jsons.get("q4_refined_results", {}).get("method_b_one_class_svm", {})
            sens_json, spec_json = q4_json.get("sensitivity"), q4_json.get("specificity")
            if sens_xlsx and sens_json:
                d = abs(float(sens_xlsx) - float(sens_json))
                s = "PASS" if d < 0.02 else "FAIL"
                checks.append({"name": "Q4_OCSVM_Sens", "status": s, "xlsx": sens_xlsx, "json": sens_json, "diff": d})
                print(f"  {s}: Q4_OCSVM_Sens — xlsx={sens_xlsx}, json={sens_json}")
            if spec_xlsx and spec_json:
                d = abs(float(spec_xlsx) - float(spec_json))
                s = "PASS" if d < 0.02 else "FAIL"
                checks.append({"name": "Q4_OCSVM_Spec", "status": s, "xlsx": spec_xlsx, "json": spec_json, "diff": d})
                print(f"  {s}: Q4_OCSVM_Spec — xlsx={spec_xlsx}, json={spec_json}")

    # === Q2 左删失 sheet ===
    ws = wb["Q2_左删失修正"]
    rows = list(ws.iter_rows(values_only=True))
    print(f"\n── Q2 左删失修正 ──")
    for r in rows[3:6]:  # data rows
        print(f"  {r[0]}: n={r[1]}, lower={r[2]}, upper={r[3]}")

    # Summary
    print(f"\n{'═' * 50}")
    passed = sum(1 for c in checks if c['status'] == 'PASS')
    failed = sum(1 for c in checks if c['status'] == 'FAIL')
    print(f"通过: {passed}, 失败: {failed}, 总计: {len(checks)}")
    for c in checks:
        if c['status'] == 'FAIL':
            print(f"  ❌ {c['name']}: xlsx={c['xlsx']}, json={c['json']}, diff={c['diff']:.4f}")

    result = {
        "round": 99, "n_total": len(checks),
        "n_passed": passed, "n_failed": failed,
        "checks": checks, "gate_passed": failed == 0,
    }
    out_path = OUT_DIR / "xlsx_json_consistency_r99.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n保存: {out_path}")

if __name__ == "__main__":
    main()
