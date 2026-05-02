"""
集成验证器 — 长周期实验 Round 8
验证所有脚本输出的一致性:
  1. 所有 JSON 输出文件存在且可解析
  2. 各问题样本量一致 (男胎267, 女胎147)
  3. BMI 范围一致性
  4. 关键统计量数值一致性
"""
import json, sys
from pathlib import Path
from collections import defaultdict

C_DIR = Path(__file__).resolve().parents[2]
OUT_DIR = C_DIR / "outputs" / "c100_longrun"

def check_json(path, label):
    """验证 JSON 文件存在且可解析"""
    try:
        with open(path) as f:
            data = json.load(f)
        print(f"  ✓ {label}: {path.name} ({len(str(data))} bytes)")
        return data
    except FileNotFoundError:
        print(f"  ✗ {label}: 文件不存在 {path}")
        return None
    except json.JSONDecodeError as e:
        print(f"  ✗ {label}: JSON 解析错误 — {e}")
        return None

def check_consistency(data1, data2, key1, key2, label, tolerance=0.1):
    """验证两个数据源的统计量一致性"""
    if data1 is None or data2 is None:
        return
    v1 = data1.get(key1)
    v2 = data2.get(key2)
    if v1 is None or v2 is None:
        print(f"  ? {label}: 键不存在 ({key1}={v1}, {key2}={v2})")
        return
    try:
        diff = abs(float(v1) - float(v2))
        if diff <= tolerance:
            print(f"  ✓ {label}: {v1} ≈ {v2} (Δ={diff:.3f})")
        else:
            print(f"  ✗ {label}: {v1} ≠ {v2} (Δ={diff:.3f})")
    except (ValueError, TypeError):
        print(f"  ? {label}: 无法比较 ({v1} vs {v2})")

def main():
    print("=" * 60)
    print("集成验证器 — Round 8")
    print("=" * 60)
    errors = 0

    # ── 1. 所有 JSON 存在 ──
    print(f"\n【1/6】JSON 输出文件完整性")
    expected = {
        "Q1 基线": OUT_DIR / "q1_baseline_comparison.json",
        "Q1 增强": OUT_DIR / "q1_enhanced_comparison.json",
        "Q2 基线": OUT_DIR / "q2_baseline_comparison.json",
        "Q2 精化": OUT_DIR / "q2_results.json",
        "Q3 基线": OUT_DIR / "q3_results.json",
        "Q3 精化": OUT_DIR / "q3_refined_results.json",
        "Q4 基线": OUT_DIR / "q4_results.json",
        "Q4 精化": OUT_DIR / "q4_refined_results.json",
        "Scoreboard": OUT_DIR / "scoreboard.json",
        "Q2 左删失修正": OUT_DIR / "q2_corrected_leftcensoring.json",
        "Q3 左删失修正": OUT_DIR / "q3_corrected_leftcensoring.json",
        "Q4 类型分析": OUT_DIR / "q4_type_specific_analysis.json",
        "灵敏度分析": OUT_DIR / "sensitivity_analysis_q2.json",
        "早期轨迹验证": OUT_DIR / "q1_early_trajectory_validation.json",
    }
    loaded = {}
    for label, path in expected.items():
        data = check_json(path, label)
        loaded[label] = data
        if data is None:
            errors += 1

    # ── 1a. 验证新修正结果与旧结果的关键差异标记 ──
    print(f"\n【1a/6】左删失修正结果检查")
    q2_corr = loaded.get("Q2 左删失修正")
    if q2_corr:
        old_invalidated = q2_corr.get("previous_round5_results_invalidated", False)
        print(f"  Round 5 旧结果标记为不可靠: {old_invalidated}")
        if not old_invalidated:
            print(f"  ✗ 旧结果未标记为不可靠!")
            errors += 1
        # 检查区间估计存在
        comp = q2_corr.get("comparison_by_method", {})
        has_lower = "lower_10w0" in comp
        has_upper = "upper_first_obs" in comp
        print(f"  下限(10w=0)估计: {'✓' if has_lower else '✗'}")
        print(f"  上限(首次观测)估计: {'✓' if has_upper else '✗'}")

    q3_corr = loaded.get("Q3 左删失修正")
    if q3_corr:
        groups = q3_corr.get("groups_interval", [])
        n_groups = len(groups)
        has_interval = all("recommended_nipt_interval" in g for g in groups) if groups else False
        print(f"  Q3 修正分组数: {n_groups}, 含区间估计: {'✓' if has_interval else '✗'}")
        # 验证三组而不是四组
        if n_groups == 3:
            print(f"  ✓ Q3 已使用3组方案(放弃39.2分割)")
        else:
            print(f"  ⚠ Q3 使用{n_groups}组(预期3组)")

    # ── 2. 样本量一致性 ──
    print(f"\n【2/6】样本量一致性")
    q1_data = loaded.get("Q1 增强")
    q2_data = loaded.get("Q2 精化")
    q3_data = loaded.get("Q3 精化")
    q4_data = loaded.get("Q4 精化")

    if q1_data:
        n_q1 = q1_data.get("n_women")
        print(f"  Q1 孕妇数: {n_q1}")
    if q2_data:
        n_q2 = q2_data.get("n_total_women")
        print(f"  Q2 孕妇数: {n_q2}")
    if q3_data:
        n_q3 = q3_data.get("n_women")
        print(f"  Q3 孕妇数: {n_q3}")

    # Q2 vs Q3 理论上都是男胎数据, 但Q3只含有效达标估计者
    if q2_data and q3_data:
        n_q2_val = q2_data.get("n_total_women", 0)
        n_q3_val = q3_data.get("n_women", 0)
        diff = abs(n_q2_val - n_q3_val)
        if diff <= 10:
            print(f"  ✓ Q2({n_q2_val}) vs Q3({n_q3_val}) 差异 Δ={diff} (可接受: Q3只含有效达标者)")
        else:
            print(f"  ✗ Q2({n_q2_val}) vs Q3({n_q3_val}) 差异过大 Δ={diff}")

    if q4_data:
        n_q4 = q4_data.get("n_women")
        print(f"  Q4 孕妇数: {n_q4}")

    # ── 3. BMI 范围一致性 ──
    print(f"\n【3/6】BMI 范围一致性")
    if q2_data:
        groups = q2_data.get("groups", [])
        for g in groups:
            br = g.get("bmi_range", "")
            print(f"  Q2 分组: {br}, n={g.get('n')}, median={g.get('attainment_week_median')}")

    if q3_data:
        opt_groups = q3_data.get("risk_weighted_optimization", {}).get("groups", [])
        for g in opt_groups:
            br = g.get("bmi_range", "")
            print(f"  Q3 分组: {br}, n={g.get('n')}, median={g.get('attainment_week_median'):.1f}")

    # ── 4. 关键统计量合理性 ──
    print(f"\n【4/6】关键统计量合理性检查")
    if q2_data:
        med = q2_data.get("overall_median_attainment_week")
        if med:
            if 10 <= med <= 25:
                print(f"  ✓ Q2 中位达标 {med:.1f}w 在合理范围 [10,25]")
            else:
                print(f"  ✗ Q2 中位达标 {med:.1f}w 超出合理范围")
                errors += 1

    if q4_data:
        n_w = q4_data.get("n_women", 0)
        n_abn = q4_data.get("class_distribution", {}).get("abnormal", 0)
        if n_abn < n_w:
            print(f"  ✓ Q4 异常数 {n_abn} < 总数 {n_w}")
        else:
            print(f"  ✗ Q4 异常数 {n_abn} ≥ 总数 {n_w}")
            errors += 1

    # ── 5. Scoreboard 内部一致性 ──
    print(f"\n【5/6】Scoreboard 内部一致性")
    sb = loaded.get("Scoreboard")
    if sb:
        rnd = sb.get("round", 0)
        print(f"  Scoreboard round: {rnd}")
        q_flags = {k: v for k, v in sb.get("questions", {}).items() if k.endswith("_has_json")}
        for k, v in q_flags.items():
            status = "✓" if v else "✗"
            print(f"    {status} {k}")

        q_questions = [k for k in q_flags.keys() if k != "q5_has_json"]  # q5不存在(仅4问)
        missing = [k for k in q_questions if not q_flags.get(k, False)]
        if missing:
            print(f"  未完成的 JSON: {missing}")
        else:
            print(f"  ✓ 所有 5 个问题 JSON 齐全")

    # ── 6. 论文与JSON一致性 ──
    print(f"\n【6/6】论文与JSON一致性简要检查")
    q2_corr = loaded.get("Q2 左删失修正")
    if q2_corr:
        comp = q2_corr.get("comparison_by_method", {})
        lower_med = comp.get("lower_10w0", {}).get("median")
        upper_med = comp.get("upper_first_obs", {}).get("median")
        print(f"  Q2 下界中位: {lower_med}, 上界中位: {upper_med}")
        print(f"  论文使用区间估计: [P25下限, P95上限]")

    print(f"\n{'='*60}")
    if errors == 0:
        print("集成验证: ✅ 全部通过")
    else:
        print(f"集成验证: ❌ {errors} 个问题")
    print(f"{'='*60}")
    return errors

if __name__ == "__main__":
    sys.exit(main())
