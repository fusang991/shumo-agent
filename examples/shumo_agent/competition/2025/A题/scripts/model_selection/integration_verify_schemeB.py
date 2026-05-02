"""
方案B集成验证脚本
验证模型选择输出完整性、数值一致性和结果合理性
"""
import sys, os, json, zipfile

BASE_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUTPUTS_DIR = os.path.join(BASE_DIR, 'outputs')
MS_OUTPUTS = os.path.join(OUTPUTS_DIR, 'model_selection')
PAPER_DIR = os.path.join(BASE_DIR, 'paper')
SCRIPTS_DIR = os.path.join(BASE_DIR, 'scripts')


def check(condition, message):
    print(f"  [{'PASS' if condition else 'FAIL'}] {message}")
    return 0 if condition else 1


def verify_model_selection_outputs():
    errors = 0
    print("\n--- 1. 模型选择输出完整性 ---")
    files = [
        'compare_kinematics_q1.json',
        'compare_kinematics_q2.json',
        'q2_scheme_A_valid.json',
        'q2_scheme_B_valid.json',
        'q3_scheme_B_results.json',
        'q4_scheme_B_results.json',
        'q5_scheme_B_results.json',
        'sensitivity_analysis_schemeB.json',
        'wind_analysis_schemeB.json',
    ]
    for f in files:
        errors += check(os.path.exists(os.path.join(MS_OUTPUTS, f)), f"{f} 存在")
    return errors


def verify_scripts_exist():
    errors = 0
    print("\n--- 2. 模型选择脚本存在 ---")
    scripts = [
        'model_selection/physics_models.py',
        'model_selection/compare_kinematics_q1.py',
        'model_selection/compare_kinematics_q2.py',
        'model_selection/solve_q3_schemeB.py',
        'model_selection/solve_q4_schemeB.py',
        'model_selection/solve_q5_schemeB.py',
        'model_selection/generate_xlsx.py',
        'model_selection/sensitivity_analysis_schemeB.py',
        'model_selection/wind_analysis_schemeB.py',
    ]
    for s in scripts:
        errors += check(os.path.exists(os.path.join(SCRIPTS_DIR, s)), f"{s} 存在")
    return errors


def verify_q1():
    errors = 0
    print("\n--- 3. Q1 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'compare_kinematics_q1.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    schemes = data.get('schemes', {})
    a_shield = schemes.get('A_free_fall', {}).get('effective_shielding_time', 0)
    b_shield = schemes.get('B_projectile', {}).get('effective_shielding_time', 0)
    errors += check(abs(a_shield - 0.0) < 0.01, f"方案A遮蔽={a_shield}s (应为0.0s)")
    errors += check(abs(b_shield - 1.45) < 0.05, f"方案B遮蔽={b_shield}s (应为≈1.45s)")
    errors += check(b_shield - a_shield > 0.5, f"差异={b_shield-a_shield:.2f}s > 0.5s门限 → 门禁触发")
    return errors


def verify_q2():
    errors = 0
    print("\n--- 4. Q2 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'compare_kinematics_q2.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    scheme_b = data.get('scheme_B', {})
    opt = scheme_b.get('optimal', {})
    shielding = opt.get('effective_shielding_s', 0)
    errors += check(abs(shielding - 4.80) < 0.2, f"方案B最优遮蔽={shielding}s (应≈4.80-4.90s)")
    return errors


def verify_q3():
    errors = 0
    print("\n--- 5. Q3 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'q3_scheme_B_results.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_effective_shielding', 0))
    errors += check(abs(total - 4.90) < 0.1, f"Q3总遮蔽={total}s (应≈4.90s)")
    return errors


def verify_q4():
    errors = 0
    print("\n--- 6. Q4 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'q4_scheme_B_results.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_effective_shielding', 0))
    errors += check(abs(total - 14.90) < 0.5, f"Q4总遮蔽={total}s (应≈14.90s)")
    return errors


def verify_q5():
    errors = 0
    print("\n--- 7. Q5 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'q5_scheme_B_results.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_effective_shielding', 0))
    errors += check(abs(total - 19.55) < 0.5, f"Q5总遮蔽={total}s (应≈19.55s)")
    return errors


def verify_xlsx():
    errors = 0
    print("\n--- 8. xlsx 输出验证 ---")
    for i in [1, 2, 3]:
        path = os.path.join(OUTPUTS_DIR, f'result{i}.xlsx')
        if not os.path.exists(path):
            errors += 1
            print(f"  [FAIL] result{i}.xlsx 不存在")
            continue
        size = os.path.getsize(path)
        errors += check(size > 1000, f"result{i}.xlsx 大小={size} bytes")
        try:
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
                has_content = any('sheet' in n.lower() or 'xl/' in n for n in names)
                errors += check(has_content, f"result{i}.xlsx 包含sheet内容")
        except zipfile.BadZipFile:
            errors += check(False, f"result{i}.xlsx 是有效的ZIP")
    return errors


def verify_sensitivity():
    errors = 0
    print("\n--- 9. 灵敏度分析(方案B)验证 ---")
    path = os.path.join(MS_OUTPUTS, 'sensitivity_analysis_schemeB.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    summary = data.get('summary', [])
    errors += check(len(summary) > 10, f"灵敏度汇总条目数={len(summary)} (>10)")
    full = data.get('full_results', {})
    errors += check('Q2_FY1_M1' in full, "Q2_FY1_M1 数据存在")
    errors += check('Q4' in full, "Q4 数据存在")
    errors += check('Q5' in full, "Q5 数据存在")
    return errors


def verify_wind():
    errors = 0
    print("\n--- 10. 风场分析(方案B)验证 ---")
    path = os.path.join(MS_OUTPUTS, 'wind_analysis_schemeB.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    for key in ['Q2_FY1_M1', 'Q4_FY2_M1', 'Q5_FY3_M1', 'Q5_FY2_M2']:
        errors += check(key in data, f"{key} 数据存在")
    # Check no-wind baseline matches expected
    if 'Q2_FY1_M1' in data:
        baseline = data['Q2_FY1_M1'].get('baseline', 0)
        errors += check(abs(baseline - 4.90) < 0.1, f"Q2无风基准={baseline}s (应≈4.90s)")
    return errors


def verify_docs():
    errors = 0
    print("\n--- 11. 文档完整性 ---")
    docs = [
        'PROJECT_STATUS.md',
        'MODEL_SELECTION.md',
        'LONG_CYCLE_SUMMARY.md',
    ]
    for d in docs:
        errors += check(os.path.exists(os.path.join(BASE_DIR, d)), f"{d} 存在")
    return errors


def verify_numerical_consistency():
    errors = 0
    print("\n--- 12. 数值一致性 ---")
    # Q1 < Q2 (Q2 can optimize, Q1 is fixed)
    q1_path = os.path.join(MS_OUTPUTS, 'compare_kinematics_q1.json')
    q2_compare_path = os.path.join(MS_OUTPUTS, 'compare_kinematics_q2.json')
    q3_path = os.path.join(MS_OUTPUTS, 'q3_scheme_B_results.json')
    if os.path.exists(q1_path) and os.path.exists(q2_compare_path):
        with open(q1_path) as f:
            q1_data = json.load(f)
            q1 = q1_data.get('schemes', {}).get('B_projectile', {}).get('effective_shielding_time', 0)
        with open(q2_compare_path) as f:
            q2_data = json.load(f)
            q2 = q2_data.get('scheme_B', {}).get('optimal', {}).get('effective_shielding_s', 0)
        errors += check(q2 >= q1, f"Q2({q2}s) >= Q1({q1}s)")

    # Q3 ≈ Q2 (single bomb optimal, extra bombs ineffective)
    if os.path.exists(q2_compare_path) and os.path.exists(q3_path):
        with open(q2_compare_path) as f:
            q2_comp = json.load(f).get('scheme_B', {}).get('optimal', {}).get('effective_shielding_s', 0)
        with open(q3_path) as f:
            q3 = json.load(f).get('total_shielding_time_s', 0)
        errors += check(abs(q3 - q2_comp) < 0.5, f"Q3({q3}s) ≈ Q2({q2_comp}s)")

    # Q4 >= Q3 (more drones)
    q4_path = os.path.join(MS_OUTPUTS, 'q4_scheme_B_results.json')
    if os.path.exists(q4_path) and os.path.exists(q3_path):
        with open(q4_path) as f:
            q4 = json.load(f).get('total_shielding_time_s', 0)
        with open(q3_path) as f:
            q3 = json.load(f).get('total_shielding_time_s', 0)
        errors += check(q4 >= q3, f"Q4({q4}s) >= Q3({q3}s)")

    # Q5 >= Q4 (more drones + missiles)
    q5_path = os.path.join(MS_OUTPUTS, 'q5_scheme_B_results.json')
    if os.path.exists(q5_path) and os.path.exists(q4_path):
        with open(q5_path) as f:
            q5 = json.load(f).get('total_shielding_time_s', 0)
        with open(q4_path) as f:
            q4 = json.load(f).get('total_shielding_time_s', 0)
        errors += check(q5 >= q4, f"Q5({q5}s) >= Q4({q4}s)")

    return errors


def main():
    print("=" * 60)
    print("  方案B 集成验证报告")
    print("=" * 60)

    total = 0
    total += verify_model_selection_outputs()
    total += verify_scripts_exist()
    total += verify_q1()
    total += verify_q2()
    total += verify_q3()
    total += verify_q4()
    total += verify_q5()
    total += verify_xlsx()
    total += verify_sensitivity()
    total += verify_wind()
    total += verify_docs()
    total += verify_numerical_consistency()

    print(f"\n{'=' * 60}")
    if total == 0:
        print("  方案B验证结果: 全部通过! ✅")
    else:
        print(f"  方案B验证结果: {total} 项未通过 ❌")
    print(f"{'=' * 60}")
    return total


if __name__ == '__main__':
    sys.exit(main())
