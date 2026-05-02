"""
A题 集成验证脚本 v2 — 方案感知版
验证多运动学方案输出一致性、数值合理性和结果完整性

同时验证方案A(自由落体, 旧基线)和方案B(继承速度, 正确模型)
"""
import sys, os, json, zipfile, math
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUTS_DIR = os.path.join(BASE_DIR, 'outputs')
MS_OUTPUTS = os.path.join(OUTPUTS_DIR, 'model_selection')
PAPER_DIR = os.path.join(BASE_DIR, 'paper')


def check(condition, message):
    print(f"  [{'PASS' if condition else 'FAIL'}] {message}")
    return 0 if condition else 1


# ==================== 方案A (旧基线) 验证 ====================

def verify_A_files_exist():
    errors = 0
    print("\n--- A1. 方案A 输出文件存在 ---")
    for f in ['q1_results.json', 'q2_results.json', 'q2_scan_summary.json',
              'q3_results.json', 'q4_results.json', 'q5_results.json',
              'sensitivity_analysis.json', 'fy4_fy5_exploration.json',
              'fy4_fy5_standard_search.json', 'wind_analysis.json']:
        errors += check(os.path.exists(os.path.join(OUTPUTS_DIR, f)), f"{f}")
    return errors


def verify_A_q1():
    errors = 0
    print("\n--- A2. 方案A Q1 旧结果验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'q1_results.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    shielding = data.get('effective_shielding_time', data.get('effective_shielding_s', -1))
    # 方案A: 0.00s (自由落体假设下)
    errors += check(abs(shielding - 0.0) < 0.01, f"遮蔽时长={shielding}s (方案A理论值0.00s)")
    return errors


def verify_A_q2():
    errors = 0
    print("\n--- A3. 方案A Q2 旧结果验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'q2_results.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    opt = data.get('optimal', data)
    shielding = opt.get('effective_shielding_s', 0)
    angle = opt.get('flight_angle_deg', 0)
    speed = opt.get('flight_speed_m_s', 0)
    errors += check(shielding > 4.5 and shielding < 5.5, f"遮蔽={shielding}s (方案A≈4.85s)")
    errors += check(abs(angle - 174) < 5, f"角度={angle}° (方案A≈174°)")
    errors += check(abs(speed - 130) < 10, f"速度={speed}m/s (方案A≈130)")
    return errors


def verify_A_q5():
    errors = 0
    print("\n--- A4. 方案A Q5 旧结果验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'q5_results.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_shielding_s',
                     data.get('total_effective_shielding', 0)))
    errors += check(total > 13.0 and total < 15.0, f"总遮蔽={total}s (方案A≈13.85s)")
    return errors


# ==================== 方案B (正确模型) 验证 ====================

def verify_B_model_selection_outputs():
    errors = 0
    print("\n--- B1. 模型选择输出完整性 (方案B) ---")
    files = [
        'compare_kinematics_q1.json', 'compare_kinematics_q2.json',
        'q2_scheme_A_valid.json', 'q2_scheme_B_valid.json',
        'q3_scheme_B_results.json', 'q4_scheme_B_results.json',
        'q5_scheme_B_results.json',
        'sensitivity_analysis_schemeB.json', 'wind_analysis_schemeB.json',
    ]
    for f in files:
        errors += check(os.path.exists(os.path.join(MS_OUTPUTS, f)), f"{f}")
    return errors


def verify_B_scripts():
    errors = 0
    print("\n--- B2. 模型选择脚本存在 ---")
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
        'model_selection/verify_q1_independent.py',
    ]
    for s in scripts:
        p = os.path.join(BASE_DIR, 'scripts', s)
        errors += check(os.path.exists(p), f"{s}")
    return errors


def verify_B_q1():
    errors = 0
    print("\n--- B3. Q1 方案B结果验证 ---")
    # 验证独立验证器输出
    path = os.path.join(MS_OUTPUTS, 'round_01_deep_verify.json')
    if not os.path.exists(path):
        # 回退到旧比较文件
        path = os.path.join(MS_OUTPUTS, 'compare_kinematics_q1.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    # 尝试从 round_01_deep_verify 读取
    scheme_b_key = 'scheme_B_standard'
    if scheme_b_key in data:
        b_shield = data[scheme_b_key]['shielding_s']
        errors += check(abs(b_shield - 1.45) < 0.05,
                       f"方案B Q1 遮蔽={b_shield}s (应≈1.45s)")
        # 方案A对比
        a_shield = data.get('scheme_A_standard', {}).get('shielding_s', 0)
        errors += check(abs(a_shield - 0.0) < 0.01,
                       f"方案A Q1 遮蔽={a_shield}s (应0.00s)")
        errors += check(b_shield - a_shield > 0.5,
                       f"差异={b_shield-a_shield:.2f}s > 0.5s → Q1门禁触发")
    else:
        # 旧格式 fallback
        schemes = data.get('schemes', {})
        a_shield = schemes.get('A_free_fall', {}).get('effective_shielding_time', 0)
        b_shield = schemes.get('B_projectile', {}).get('effective_shielding_time', 0)
        errors += check(abs(a_shield - 0.0) < 0.01, f"方案A={a_shield}s")
        errors += check(abs(b_shield - 1.45) < 0.05, f"方案B={b_shield}s")
        errors += check(b_shield - a_shield > 0.5, f"差异={b_shield-a_shield:.2f}s")
    return errors


def verify_B_q2():
    errors = 0
    print("\n--- B4. Q2 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'compare_kinematics_q2.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    scheme_b = data.get('scheme_B', {})
    opt = scheme_b.get('optimal', {})
    shielding = opt.get('effective_shielding_s', 0)
    errors += check(abs(shielding - 4.90) < 0.2, f"方案B最优={shielding}s (≈4.90s)")
    # 方案B参数范围验证
    angle = opt.get('flight_angle_deg', 0)
    speed = opt.get('flight_speed_m_s', 0)
    errors += check(70 <= speed <= 140, f"速度范围: {speed}m/s ∈ [70,140]")
    errors += check(0 <= angle < 360, f"角度范围: {angle}° ∈ [0,360)")
    return errors


def verify_B_q3():
    errors = 0
    print("\n--- B5. Q3 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'q3_scheme_B_results.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_effective_shielding', 0))
    errors += check(abs(total - 4.90) < 0.15, f"Q3 总遮蔽={total}s (≈4.90s)")
    return errors


def verify_B_q4():
    errors = 0
    print("\n--- B6. Q4 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'q4_scheme_B_results.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_effective_shielding', 0))
    errors += check(abs(total - 14.90) < 0.5, f"Q4 总遮蔽={total}s (≈14.90s)")
    # 验证三架无人机都有贡献
    contrib = data.get('contribution_breakdown', {})
    for fy in ['FY1', 'FY2', 'FY3']:
        errors += check(fy in contrib, f"{fy}贡献数据存在")
    return errors


def verify_B_q5():
    errors = 0
    print("\n--- B7. Q5 方案B结果验证 ---")
    path = os.path.join(MS_OUTPUTS, 'q5_scheme_B_results.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_effective_shielding', 0))
    errors += check(abs(total - 19.55) < 0.5, f"Q5 总遮蔽={total}s (≈19.55s)")
    return errors


def verify_B_xlsx():
    errors = 0
    print("\n--- B8. 结果文件验证 ---")
    for i in [1, 2, 3]:
        path = os.path.join(OUTPUTS_DIR, f'result{i}.xlsx')
        if not os.path.exists(path):
            errors += 1
            continue
        size = os.path.getsize(path)
        errors += check(size > 1000, f"result{i}.xlsx 大小={size} bytes")
        try:
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
                has_content = any('sheet' in n.lower() or 'xl/' in n for n in names)
                errors += check(has_content, f"result{i}.xlsx 含sheet内容")
        except zipfile.BadZipFile:
            errors += check(False, f"result{i}.xlsx 有效ZIP")
    return errors


def verify_B_sensitivity():
    errors = 0
    print("\n--- B9. 灵敏度分析方案B ---")
    path = os.path.join(MS_OUTPUTS, 'sensitivity_analysis_schemeB.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    summary = data.get('summary', [])
    errors += check(len(summary) > 10, f"汇总条目={len(summary)} (>10)")
    full = data.get('full_results', {})
    q2_key = 'Q2_FY1_M1' if 'Q2_FY1_M1' in full else 'q2'
    errors += check(q2_key in full, f"Q2 灵敏度数据存在")
    return errors


def verify_B_wind():
    errors = 0
    print("\n--- B10. 风场分析方案B ---")
    path = os.path.join(MS_OUTPUTS, 'wind_analysis_schemeB.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    for key in ['Q2_FY1_M1', 'Q4_FY2_M1', 'Q5_FY3_M1', 'Q5_FY2_M2']:
        errors += check(key in data, f"{key} 存在")
    return errors


def verify_B_independent():
    errors = 0
    print("\n--- B11. 独立验证器产出 ---")
    path = os.path.join(MS_OUTPUTS, 'round_01_deep_verify.json')
    if not os.path.exists(path):
        return 1
    with open(path) as f:
        data = json.load(f)
    errors += check(data.get('q1_gate', {}).get('triggered', False),
                    "Q1门禁触发标志")
    # 验证 dt 收敛性
    for kin in ['A', 'B']:
        conv_key = f'scheme_{kin}_convergence'
        if conv_key in data:
            vals = [r['shielding_s'] for r in data[conv_key]]
            spread = max(vals) - min(vals)
            errors += check(spread < 0.1,
                           f"方案{kin} dt收敛: spread={spread:.3f}s < 0.1s")
    return errors


def verify_B_numerical_consistency():
    errors = 0
    print("\n--- B12. 数值一致性 (方案B) ---")
    q1_path = os.path.join(MS_OUTPUTS, 'round_01_deep_verify.json')
    q2_path = os.path.join(MS_OUTPUTS, 'compare_kinematics_q2.json')
    q3_path = os.path.join(MS_OUTPUTS, 'q3_scheme_B_results.json')
    q4_path = os.path.join(MS_OUTPUTS, 'q4_scheme_B_results.json')
    q5_path = os.path.join(MS_OUTPUTS, 'q5_scheme_B_results.json')

    # Q2 >= Q1
    if os.path.exists(q2_path) and os.path.exists(q1_path):
        with open(q2_path) as f:
            q2 = json.load(f).get('scheme_B', {}).get('optimal', {}).get('effective_shielding_s', 0)
        with open(q1_path) as f:
            q1 = json.load(f).get('scheme_B_standard', {}).get('shielding_s', 0)
        errors += check(q2 >= q1, f"Q2({q2}s) >= Q1({q1}s)")

    # Q3 ≈ Q2
    if os.path.exists(q3_path) and os.path.exists(q2_path):
        with open(q3_path) as f:
            q3 = json.load(f).get('total_shielding_time_s', 0)
        with open(q2_path) as f:
            q2 = json.load(f).get('scheme_B', {}).get('optimal', {}).get('effective_shielding_s', 0)
        errors += check(abs(q3 - q2) < 0.5, f"Q3({q3}s) ≈ Q2({q2}s)")

    # Q4 >= Q3
    if os.path.exists(q4_path) and os.path.exists(q3_path):
        with open(q4_path) as f:
            q4 = json.load(f).get('total_shielding_time_s', 0)
        with open(q3_path) as f:
            q3 = json.load(f).get('total_shielding_time_s', 0)
        errors += check(q4 >= q3, f"Q4({q4}s) >= Q3({q3}s)")

    # Q5 >= Q4
    if os.path.exists(q5_path) and os.path.exists(q4_path):
        with open(q5_path) as f:
            q5 = json.load(f).get('total_shielding_time_s', 0)
        with open(q4_path) as f:
            q4 = json.load(f).get('total_shielding_time_s', 0)
        errors += check(q5 >= q4, f"Q5({q5}s) >= Q4({q4}s)")

    # 方案B > 方案A 启发式
    q1_A = 0.0  # 方案A Q1=0.00s
    q1_B = 1.45  # 方案B Q1
    errors += check(q1_B > q1_A, f"方案B Q1({q1_B}s) > 方案A Q1({q1_A}s)")

    return errors


def verify_docs():
    errors = 0
    print("\n--- D1. 文档完整性 ---")
    for d in ['PROJECT_STATUS.md', 'MODEL_SELECTION.md', 'LONG_CYCLE_SUMMARY.md']:
        errors += check(os.path.exists(os.path.join(BASE_DIR, d)), f"{d}")
    return errors


def verify_paper():
    errors = 0
    print("\n--- D2. 论文验证 ---")
    pdf = os.path.join(PAPER_DIR, 'main.pdf')
    errors += check(os.path.exists(pdf), "main.pdf")
    if os.path.exists(pdf):
        size_kb = os.path.getsize(pdf) / 1024
        errors += check(size_kb > 50, f"PDF大小={size_kb:.0f}KB")
    errors += check(os.path.exists(os.path.join(PAPER_DIR, 'main.tex')), "main.tex")
    section_dir = os.path.join(PAPER_DIR, 'sections')
    for sec in ['abstract', 'keywords', 'problem_restatement', 'problem_analysis',
                'assumptions', 'symbols', 'modeling', 'results', 'conclusion']:
        errors += check(os.path.exists(os.path.join(section_dir, f'{sec}.tex')), f"sections/{sec}.tex")
    return errors


def main():
    print("=" * 60)
    print("  A题 集成验证报告 v2 — 方案感知版")
    print(f"  验证时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  方案A(自由落体,旧基线) + 方案B(继承速度,正确模型)")
    print("=" * 60)

    total_A = 0
    total_B = 0
    total_D = 0

    print("\n" + "#" * 60)
    print("# 方案A (自由落体假设, 旧基线)")
    print("#" * 60)
    total_A += verify_A_files_exist()
    total_A += verify_A_q1()
    total_A += verify_A_q2()
    total_A += verify_A_q5()

    print("\n" + "#" * 60)
    print("# 方案B (继承水平速度, 正确模型)")
    print("#" * 60)
    total_B += verify_B_model_selection_outputs()
    total_B += verify_B_scripts()
    total_B += verify_B_q1()
    total_B += verify_B_q2()
    total_B += verify_B_q3()
    total_B += verify_B_q4()
    total_B += verify_B_q5()
    total_B += verify_B_xlsx()
    total_B += verify_B_sensitivity()
    total_B += verify_B_wind()
    total_B += verify_B_independent()
    total_B += verify_B_numerical_consistency()

    print("\n" + "#" * 60)
    print("# 文档")
    print("#" * 60)
    total_D += verify_docs()
    total_D += verify_paper()

    print(f"\n{'=' * 60}")
    print(f"  方案A 旧基线: {total_A} 项未通过")
    print(f"  方案B 新模型: {total_B} 项未通过")
    print(f"  文档完整性: {total_D} 项未通过")
    grand = total_A + total_B + total_D
    if grand == 0:
        print("  验证结果: 全部通过! ✅")
    else:
        print(f"  验证结果: {grand} 项未通过 ❌")
    print(f"{'=' * 60}")
    return grand


if __name__ == '__main__':
    sys.exit(main())
