"""
集成验证脚本
验证所有求解器一致性、输出完整性和结果合理性
"""

import sys
import os
import json
import zipfile
from datetime import datetime

SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), 'scripts')
OUTPUTS_DIR = os.path.join(os.path.dirname(__file__), 'outputs')
PAPER_DIR = os.path.join(os.path.dirname(__file__), 'paper')


def check(condition, message):
    """验证检查"""
    if condition:
        print(f"  [PASS] {message}")
        return 0
    else:
        print(f"  [FAIL] {message}")
        return 1


def verify_files_exist():
    errors = 0
    print("\n--- 1. 输出文件完整性 ---")
    for f in [
        'q1_results.json', 'q2_results.json', 'q2_scan_summary.json',
        'q3_results.json', 'q4_results.json', 'q5_results.json',
        'sensitivity_analysis.json', 'fy4_fy5_exploration.json',
        'fy4_fy5_standard_search.json', 'wind_analysis.json',
        'result1.xlsx', 'result2.xlsx', 'result3.xlsx',
    ]:
        errors += check(os.path.exists(os.path.join(OUTPUTS_DIR, f)), f"{f} 存在")
    return errors


def verify_q1_result():
    errors = 0
    print("\n--- 2. Q1 结果验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'q1_results.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    shielding = data.get('effective_shielding_time', data.get('effective_shielding_s', -1))
    errors += check(abs(shielding - 0.0) < 0.01, f"遮蔽时长 = {shielding}s (应为 0.0s)")
    return errors


def verify_q2_result():
    errors = 0
    print("\n--- 3. Q2 结果验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'q2_results.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    opt = data.get('optimal', data)
    shielding = opt.get('effective_shielding_s', 0)
    angle = opt.get('flight_angle_deg', 0)
    speed = opt.get('flight_speed_m_s', 0)
    errors += check(shielding > 4.5 and shielding < 5.5, f"遮蔽时长 = {shielding}s (应在 4.5-5.5s)")
    errors += check(abs(angle - 174) < 5, f"优化角度 = {angle}° (应 ≈174°)")
    errors += check(abs(speed - 130) < 10, f"优化速度 = {speed} m/s (应 ≈130 m/s)")

    scan_path = os.path.join(OUTPUTS_DIR, 'q2_scan_summary.json')
    if os.path.exists(scan_path):
        with open(scan_path, 'r') as f:
            scan = json.load(f)
        errors += check(len(scan) > 0, f"扫描结果有效条目数 = {len(scan)}")
    return errors


def verify_q3_result():
    errors = 0
    print("\n--- 4. Q3 结果验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'q3_results.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    shielding = data.get('total_shielding_time_s', data.get('effective_shielding_s', 0))
    errors += check(shielding > 0, f"遮蔽时长 > 0 ({shielding}s)")
    errors += check(shielding < 6.0, f"遮蔽时长 < 6s ({shielding}s, 受相对速度约束)")
    return errors


def verify_q5_result():
    errors = 0
    print("\n--- 5. Q5 结果验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'q5_results.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    total = data.get('total_shielding_time_s', data.get('total_shielding_s', data.get('total_effective_shielding', 0)))
    errors += check(total > 13.0, f"总遮蔽时长 = {total}s (应 ≈13.85s)")
    errors += check(total < 15.0, f"总遮蔽时长 < 15s ({total}s)")
    return errors


def verify_sensitivity():
    errors = 0
    print("\n--- 6. 灵敏度分析验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'sensitivity_analysis.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    errors += check('q2' in data, "Q2灵敏度数据存在")
    errors += check('q5' in data, "Q5灵敏度数据存在")
    errors += check(len(data.get('summary', [])) > 0, "灵敏度汇总存在")
    return errors


def verify_fy4fy5():
    errors = 0
    print("\n--- 7. FY4/FY5 探索验证 ---")
    for name in ['fy4_fy5_exploration.json', 'fy4_fy5_standard_search.json']:
        path = os.path.join(OUTPUTS_DIR, name)
        if not os.path.exists(path):
            errors += 1
            continue
        with open(path, 'r') as f:
            data = json.load(f)
        if 'fy4_fy5_exploration' in name:
            for drone_id in ['FY4', 'FY5']:
                drone_data = data.get(drone_id, {})
                valid = drone_data.get('total_valid', len(drone_data.get('best_overall', [])))
                errors += check(valid == 0, f"{drone_id}: 有效方案数={valid} (应为0, 几何约束)")
    return errors


def verify_wind():
    errors = 0
    print("\n--- 8. 风场分析验证 ---")
    path = os.path.join(OUTPUTS_DIR, 'wind_analysis.json')
    if not os.path.exists(path):
        return 1
    with open(path, 'r') as f:
        data = json.load(f)
    results = data.get('wind_results', [])
    errors += check(len(results) > 0, f"风场场景数 = {len(results)}")
    return errors


def verify_paper():
    errors = 0
    print("\n--- 9. 论文验证 ---")
    pdf_path = os.path.join(PAPER_DIR, 'main.pdf')
    errors += check(os.path.exists(pdf_path), "main.pdf 存在")
    if os.path.exists(pdf_path):
        size_kb = os.path.getsize(pdf_path) / 1024
        errors += check(size_kb > 50, f"PDF大小 = {size_kb:.0f} KB (> 50 KB)")
    errors += check(os.path.exists(os.path.join(PAPER_DIR, 'main.tex')), "main.tex 存在")

    section_dir = os.path.join(PAPER_DIR, 'sections')
    for sec in ['abstract.tex', 'keywords.tex', 'problem_restatement.tex',
                 'problem_analysis.tex', 'assumptions.tex', 'symbols.tex',
                 'modeling.tex', 'results.tex', 'conclusion.tex']:
        errors += check(os.path.exists(os.path.join(section_dir, sec)), f"sections/{sec} 存在")
    return errors


def verify_xlsx():
    errors = 0
    print("\n--- 10. xlsx 输出验证 ---")
    for i in [1, 2, 3]:
        path = os.path.join(OUTPUTS_DIR, f'result{i}.xlsx')
        if not os.path.exists(path):
            errors += 1
            continue
        size = os.path.getsize(path)
        errors += check(size > 1000, f"result{i}.xlsx 大小 = {size} bytes")
        try:
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
                has_content = any('sheet' in n.lower() or 'xl/' in n for n in names)
                errors += check(has_content, f"result{i}.xlsx 包含sheet内容")
        except zipfile.BadZipFile:
            errors += check(False, f"result{i}.xlsx 是有效的ZIP")
    return errors


def verify_figures():
    errors = 0
    print("\n--- 11. 图形验证 ---")
    figures_dir = os.path.join(OUTPUTS_DIR, 'figures')
    if not os.path.isdir(figures_dir):
        return 1
    for fig in ['q2_scene_3d.png', 'shielding_timeline.png']:
        path = os.path.join(figures_dir, fig)
        if not os.path.exists(path):
            errors += 1
        else:
            size_kb = os.path.getsize(path) / 1024
            errors += check(size_kb > 10, f"figures/{fig} 大小 = {size_kb:.0f} KB")
    return errors


def verify_project_status():
    errors = 0
    print("\n--- 12. 项目状态文档验证 ---")
    errors += check(os.path.exists(os.path.join(os.path.dirname(__file__), 'PROJECT_STATUS.md')), "PROJECT_STATUS.md 存在")
    return errors


def check_numerical_consistency():
    errors = 0
    print("\n--- 13. 跨场景数值一致性 ---")
    q1_shielding = 0.0
    path = os.path.join(OUTPUTS_DIR, 'q1_results.json')
    if os.path.exists(path):
        with open(path, 'r') as f:
            q1_shielding = json.load(f).get('effective_shielding_time', 0)

    q2_shielding = 0.0
    path = os.path.join(OUTPUTS_DIR, 'q2_results.json')
    if os.path.exists(path):
        with open(path, 'r') as f:
            opt = json.load(f).get('optimal', {})
            q2_shielding = opt.get('effective_shielding_s', 0)

    errors += check(q2_shielding >= q1_shielding, f"Q2({q2_shielding}s) >= Q1({q1_shielding}s)")

    q3_shielding = 0.0
    path = os.path.join(OUTPUTS_DIR, 'q3_results.json')
    if os.path.exists(path):
        with open(path, 'r') as f:
            q3_shielding = json.load(f).get('total_shielding_time_s', 0)
    errors += check(q3_shielding <= q2_shielding * 1.1, f"Q3({q3_shielding}s) <= Q2×1.1({q2_shielding*1.1:.1f}s)")

    q4_total = 0.0
    path = os.path.join(OUTPUTS_DIR, 'q4_results.json')
    if os.path.exists(path):
        with open(path, 'r') as f:
            q4_data = json.load(f)
            q4_total = q4_data.get('total_shielding_time_s', q4_data.get('total_shielding_s', 0))

    q5_total = 0.0
    path = os.path.join(OUTPUTS_DIR, 'q5_results.json')
    if os.path.exists(path):
        with open(path, 'r') as f:
            q5_data = json.load(f)
            q5_total = q5_data.get('total_shielding_time_s', q5_data.get('total_shielding_s', q5_data.get('total_effective_shielding', 0)))

    errors += check(q5_total > q4_total, f"Q5({q5_total}s) > Q4({q4_total}s)")
    return errors


def main():
    print("=" * 60)
    print("  A题 集成验证报告")
    print(f"  验证时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    total_errors = 0
    total_errors += verify_files_exist()
    total_errors += verify_q1_result()
    total_errors += verify_q2_result()
    total_errors += verify_q3_result()
    total_errors += verify_q5_result()
    total_errors += verify_sensitivity()
    total_errors += verify_fy4fy5()
    total_errors += verify_wind()
    total_errors += verify_paper()
    total_errors += verify_xlsx()
    total_errors += verify_figures()
    total_errors += verify_project_status()
    total_errors += check_numerical_consistency()

    print(f"\n{'=' * 60}")
    if total_errors == 0:
        print("  验证结果: 全部通过!")
    else:
        print(f"  验证结果: {total_errors} 项未通过")
    print(f"{'=' * 60}")
    return total_errors


if __name__ == '__main__':
    sys.exit(main())
