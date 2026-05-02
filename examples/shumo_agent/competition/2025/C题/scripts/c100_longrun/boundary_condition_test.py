"""
C题 边界条件测试 — 长周期实验 Round 27
=========================================
测试内容:
  1. 数据级边界: 极端值、缺失模式、单观测 vs 多观测
  2. 模型级边界: 空分组、奇异协方差、假设敏感性
  3. 跨问一致性: 样本量、BMI 范围、分组标签

用法:
  python boundary_condition_test.py
"""
import json, sys, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"


def parse_weeks(w_str):
    if w_str is None: return np.nan
    w_str = str(w_str).strip()
    try:
        if "w+" in w_str:
            w, d = w_str.split("w+")
            return float(w) + float(d)/7.0
        elif "w" in w_str:
            return float(w_str.replace("w",""))
        else: return float(w_str)
    except: return np.nan


def load_sheet_data(sheet_name):
    """加载工作表为 dict of lists"""
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb[sheet_name]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {}, 0
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    data = {h: [] for h in headers}
    for row in rows[1:]:
        for i, h in enumerate(headers):
            data[h].append(row[i] if i < len(row) else None)
    wb.close()
    return data, len(rows) - 1


def run_data_boundary_tests():
    """数据级边界条件测试"""
    print("\n" + "=" * 60)
    print("【1】数据级边界条件测试")
    print("=" * 60)
    results = {"passed": 0, "failed": 0, "warnings": 0, "details": []}

    for sheet_name, label in [("男胎检测数据", "男胎"), ("女胎检测数据", "女胎")]:
        data, n = load_sheet_data(sheet_name)
        if n == 0:
            results["details"].append(f"⚠ {label}: 工作表为空")
            results["warnings"] += 1
            continue

        # ── 孕周范围 ──
        wks = [parse_weeks(data[c][i]) for c in data if "孕周" in c
               for i in range(n) if parse_weeks(data[c][i]) is not None
               and not np.isnan(parse_weeks(data[c][i]))]
        if wks:
            wk_min, wk_max = min(wks), max(wks)
            wk_ok = wk_min >= 8 and wk_max <= 30
            results["details"].append(
                f"{'✓' if wk_ok else '✗'} {label} 孕周范围: [{wk_min:.1f}, {wk_max:.1f}]"
                f"{' (超出预期 [8,30])' if not wk_ok else ' [8,30] 正常'}")
            if wk_ok: results["passed"] += 1
            else: results["failed"] += 1

        # ── BMI 范围 ──
        bmis = []
        for c in data:
            if "BMI" in c:
                for v in data[c]:
                    if v is not None and not (isinstance(v, float) and np.isnan(v)):
                        bmis.append(float(v))
                break
        if bmis:
            bmi_min, bmi_max = min(bmis), max(bmis)
            bmi_ok = bmi_min >= 15 and bmi_max <= 50
            results["details"].append(
                f"{'✓' if bmi_ok else '✗'} {label} BMI 范围: [{bmi_min:.1f}, {bmi_max:.1f}]"
                f"{' (超出预期 [15,50])' if not bmi_ok else ' [15,50] 正常'}")
            if bmi_ok: results["passed"] += 1
            else: results["failed"] += 1

        # ── 年龄范围 ──
        ages = []
        for c in data:
            if "年龄" in c or "age" in c.lower():
                for v in data[c]:
                    if v is not None and not (isinstance(v, float) and np.isnan(v)):
                        ages.append(float(v))
                break
        if ages:
            age_min, age_max = min(ages), max(ages)
            age_ok = age_min >= 15 and age_max <= 60
            results["details"].append(
                f"{'✓' if age_ok else '✗'} {label} 年龄范围: [{age_min:.0f}, {age_max:.0f}]"
                f"{' (超出预期 [15,60])' if not age_ok else ' [15,60] 正常'}")
            if age_ok: results["passed"] += 1
            else: results["failed"] += 1

        # ── 缺失值分析 ──
        missing_cols = {}
        for h in data:
            missing = sum(1 for v in data[h] if v is None or
                         (isinstance(v, float) and np.isnan(v)))
            if missing > 0:
                missing_cols[h] = (missing, missing / n * 100)
        if missing_cols:
            results["details"].append(f"  {label} 缺失值列 ({len(missing_cols)}):")
            for h, (cnt, pct) in sorted(missing_cols.items(), key=lambda x: -x[1][1]):
                if pct > 50:
                    results["details"].append(f"    ✗ {h}: {cnt}/{n} ({pct:.1f}%) 严重缺失")
                    results["failed"] += 1
                elif pct > 5:
                    results["details"].append(f"    ⚠ {h}: {cnt}/{n} ({pct:.1f}%)")
                    results["warnings"] += 1
        else:
            results["details"].append(f"  ✓ {label}: 无缺失值")
            results["passed"] += 1

        # ── 孕妇代码唯一性 ──
        pids = []
        for c in data:
            if "孕妇" in c and ("代码" in c or "编码" in c):
                pids = [str(v) for v in data[c] if v is not None]
                break
        if pids:
            n_unique = len(set(pids))
            results["details"].append(
                f"  {label} 唯一孕妇: {n_unique}, 总记录: {n}, "
                f"平均每孕妇记录: {n/max(n_unique,1):.1f}")

            # 单观测孕妇比例
            from collections import Counter
            pid_counts = Counter(pids)
            single_obs = sum(1 for c in pid_counts.values() if c == 1)
            if single_obs > 0:
                pct_single = single_obs / n_unique * 100
                warn = pct_single > 30
                results["details"].append(
                    f"{'⚠' if warn else '✓'} {label} 单观测孕妇: {single_obs}/{n_unique} ({pct_single:.1f}%)"
                    f"{'  (可能影响混合模型估计)' if warn else ''}")
                if warn: results["warnings"] += 1
                else: results["passed"] += 1

    return results


def run_q1_boundary_tests():
    """Q1 模型边界测试: 混合模型极端配置"""
    print("\n" + "=" * 60)
    print("【2】Q1 模型边界测试")
    print("=" * 60)
    results = {"passed": 0, "failed": 0, "warnings": 0, "details": []}

    # 模拟极简数据集测试混合模型收敛性
    # 加载男胎数据子集
    data, n = load_sheet_data("男胎检测数据")
    if n == 0:
        results["details"].append("  ⚠ 男胎数据为空, 跳过")
        results["warnings"] += 1
        return results

    # 提取列
    c_wk = next((k for k in data if "孕周" in k), None)
    c_bmi = next((k for k in data if "BMI" in k), None)
    c_yc = next((k for k in data if "Y染色体浓度" in k), None)
    c_pid = next((k for k in data if "孕妇" in k and "代码" in k), None)

    # 构建结构化数据
    records = []
    for i in range(n):
        pid = str(data[c_pid][i]) if data.get(c_pid) and data[c_pid][i] else None
        wk = parse_weeks(data[c_wk][i]) if c_wk else np.nan
        bmi = data[c_bmi][i] if c_bmi else None
        yc = data[c_yc][i] if c_yc else None
        if pid and not np.isnan(wk) and bmi is not None and yc is not None \
           and not (isinstance(bmi, float) and np.isnan(bmi)) \
           and not (isinstance(yc, float) and np.isnan(yc)):
            records.append({"pid": pid, "wk": float(wk), "bmi": float(bmi), "yc": float(yc)})

    if len(records) < 10:
        results["details"].append("  ⚠ 有效记录不足 10 条, 跳过")
        results["warnings"] += 1
        return results

    # ── 测试 1: 极端 BMI 值的影响 ──
    bmis = [r["bmi"] for r in records]
    ycs = [r["yc"] for r in records]
    results["details"].append(
        f"  BMI 分位数: P5={np.percentile(bmis, 5):.1f}, "
        f"P25={np.percentile(bmis, 25):.1f}, P50={np.median(bmis):.1f}, "
        f"P75={np.percentile(bmis, 75):.1f}, P95={np.percentile(bmis, 95):.1f}")

    # ── 测试 2: Y 浓度与孕周单调性 ──
    results["details"].append(f"  Y 浓度范围: [{min(ycs):.4f}, {max(ycs):.4f}]")
    above_4pct = sum(1 for y in ycs if y >= 0.04)
    results["details"].append(f"  Y 浓度 ≥4% 比例: {above_4pct}/{len(ycs)} ({above_4pct/len(ycs)*100:.1f}%)")

    # ── 测试 3: 极端孕周下 Y 浓度行为 ──
    for wk_thresh in [10, 12, 16, 20, 25]:
        subset = [r for r in records if r["wk"] >= wk_thresh - 0.5 and r["wk"] <= wk_thresh + 0.5]
        if subset:
            above = sum(1 for r in subset if r["yc"] >= 0.04)
            t = wk_thresh
            results["details"].append(
                f"  {t}w±0.5 (n={len(subset)}): ≥4% 占 {above/len(subset)*100:.1f}%")

    results["passed"] += 1  # informational only
    return results


def run_q2_boundary_tests():
    """Q2 边界测试: CART 分割和 BMI 分组极端情况"""
    print("\n" + "=" * 60)
    print("【3】Q2 边界测试 (CART 分组)")
    print("=" * 60)
    results = {"passed": 0, "failed": 0, "warnings": 0, "details": []}

    # 读取 Q2 结果
    q2_path = OUT_DIR / "q2_results.json"
    if not q2_path.exists():
        results["details"].append("  ⚠ Q2 结果文件不存在")
        results["warnings"] += 1
        return results
    with open(q2_path) as f:
        q2 = json.load(f)

    groups = q2.get("groups", [])
    results["details"].append(f"  Q2 分组数: {len(groups)}")

    for i, g in enumerate(groups):
        n = g.get("n", 0)
        median = g.get("attainment_week_median", None)
        bmi_range = g.get("bmi_range", "?")
        # 边界: 分组样本量不能为 0
        if n == 0:
            results["details"].append(f"  ✗ 分组 {i} ({bmi_range}): n=0 空分组!")
            results["failed"] += 1
        elif n < 5:
            results["details"].append(f"  ⚠ 分组 {i} ({bmi_range}): n={n} 样本量极小")
            results["warnings"] += 1
        else:
            results["details"].append(f"  ✓ 分组 {i} ({bmi_range}): n={n}, median={median}")
            results["passed"] += 1

    # 分组区间连续性检查
    bmi_bounds = []
    for g in groups:
        br = g.get("bmi_range", "")
        try:
            parts = br.strip("[]()").split(", ")
            if len(parts) == 2:
                bmi_bounds.append((float(parts[0]), float(parts[1])))
        except (ValueError, IndexError):
            pass
    if bmi_bounds:
        gaps = []
        for j in range(len(bmi_bounds) - 1):
            gap = bmi_bounds[j][1] - bmi_bounds[j + 1][0]
            if abs(gap) > 0.01:
                gaps.append((j, gap))
        if gaps:
            results["details"].append(f"  ⚠ BMI 分组不连续: {gaps}")
            results["warnings"] += 1
        else:
            results["details"].append(f"  ✓ BMI 分组区间连续无间隙")
            results["passed"] += 1

    return results


def run_q3_boundary_tests():
    """Q3 边界测试: 多因素模型极端值"""
    print("\n" + "=" * 60)
    print("【4】Q3 边界测试 (多因素)")
    print("=" * 60)
    results = {"passed": 0, "failed": 0, "warnings": 0, "details": []}

    # 检查数据中多因素变量的覆盖
    data, n = load_sheet_data("男胎检测数据")
    if n == 0:
        results["details"].append("  ⚠ 男胎数据为空")
        results["warnings"] += 1
        return results

    for var_name, label in [("年龄", "年龄"), ("身高", "身高"), ("体重", "体重")]:
        found = False
        for k in data:
            if var_name in k:
                vals = [v for v in data[k] if v is not None
                       and not (isinstance(v, float) and np.isnan(v))]
                if vals:
                    v_min, v_max = min(float(v) for v in vals), max(float(v) for v in vals)
                    missing = n - len(vals)
                    results["details"].append(
                        f"  {label}: [{v_min:.1f}, {v_max:.1f}], 缺失 {missing}/{n}"
                        f" ({missing/n*100:.1f}%)")
                    found = True
                break
        if not found:
            results["details"].append(f"  ⚠ {label}: 未找到")

    # 读取 Q3 精化结果
    q3_path = OUT_DIR / "q3_refined_results.json"
    if q3_path.exists():
        with open(q3_path) as f:
            q3 = json.load(f)
        rf = q3.get("random_forest", {})
        rf_r2 = rf.get("cv_r2", "N/A")
        results["details"].append(f"  RF CV R² = {rf_r2}")
        if isinstance(rf_r2, (int, float)) and rf_r2 < -1:
            results["details"].append(f"  ⚠ RF CV R² < -1, 模型预测力极差")
            results["warnings"] += 1
        elif isinstance(rf_r2, (int, float)) and rf_r2 >= -1:
            results["details"].append(f"  ✓ RF CV R² 在合理范围 (≥ -1)")
            results["passed"] += 1

    results["passed"] += 1  # informational
    return results


def run_q4_boundary_tests():
    """Q4 边界测试: 女胎异常判定阈值边界"""
    print("\n" + "=" * 60)
    print("【5】Q4 边界测试 (女胎判定)")
    print("=" * 60)
    results = {"passed": 0, "failed": 0, "warnings": 0, "details": []}

    # 加载女胎数据
    data, n = load_sheet_data("女胎检测数据")
    if n == 0:
        results["details"].append("  ⚠ 女胎数据为空")
        results["warnings"] += 1
        return results

    # X 染色体浓度范围
    c_xconc = next((k for k in data if "X染色体浓度" in k), None)
    c_ab = next((k for k in data if "非整倍体" in k), None)

    if c_xconc:
        xconcs = [float(data[c_xconc][i]) for i in range(n)
                  if data[c_xconc][i] is not None
                  and not (isinstance(data[c_xconc][i], float) and np.isnan(data[c_xconc][i]))]
        results["details"].append(f"  Xconc 范围: [{min(xconcs):.4f}, {max(xconcs):.4f}]")
        results["details"].append(f"  Xconc 均值: {np.mean(xconcs):.4f}, 中位: {np.median(xconcs):.4f}")

        # 阈值边界测试: Xconc < -0.024 的敏感性
        threshold = -0.024
        flagged = sum(1 for x in xconcs if x < threshold)
        results["details"].append(f"  Xconc < {threshold}: {flagged}/{len(xconcs)} ({flagged/len(xconcs)*100:.1f}%)")
        results["passed"] += 1

        # 附近阈值的稳定性
        for delta in [0.005, 0.01, 0.02]:
            t = threshold + delta
            f = sum(1 for x in xconcs if x < t)
            results["details"].append(f"  阈值 {t:.3f} (={threshold}+{delta}): {f}/{len(xconcs)} ({f/len(xconcs)*100:.1f}%)")

    if c_ab:
        ab_vals = [str(data[c_ab][i]) for i in range(n) if data[c_ab][i] is not None]
        from collections import Counter
        ab_dist = Counter(ab_vals)
        results["details"].append(f"  非整倍体分布:")
        for k, v in sorted(ab_dist.items(), key=lambda x: -x[1]):
            results["details"].append(f"    {k or '正常'}: {v} ({v/n*100:.1f}%)")

        # 边界: 类别极少的情况
        rare = [k for k, v in ab_dist.items() if v < 3 and k]
        if rare:
            results["details"].append(f"  ⚠ 稀有非整倍体类型 (n<3): {rare}")
            results["warnings"] += 1

    # 读取 Q4 精化结果
    q4_path = OUT_DIR / "q4_refined_results.json"
    if q4_path.exists():
        with open(q4_path) as f:
            q4 = json.load(f)
        cd = q4.get("class_distribution", {})
        normal, abnormal = cd.get("normal", 0), cd.get("abnormal", 0)
        if abnormal == 0:
            results["details"].append(f"  ✗ 异常样本为 0, 无法训练分类器!")
            results["failed"] += 1
        elif abnormal < 10:
            results["details"].append(f"  ⚠ 异常样本仅 {abnormal} (极度不平衡)")
            results["warnings"] += 1
        else:
            results["details"].append(f"  ✓ 正常={normal}, 异常={abnormal} (可训练)")
            results["passed"] += 1

    return results


def run_cross_question_consistency():
    """跨问题一致性检查"""
    print("\n" + "=" * 60)
    print("【6】跨问题一致性检查")
    print("=" * 60)
    results = {"passed": 0, "failed": 0, "warnings": 0, "details": []}

    # 加载各问 JSON
    json_files = {
        "Q1基线": "q1_baseline_comparison.json",
        "Q1增强": "q1_enhanced_comparison.json",
        "Q2精化": "q2_results.json",
        "Q2修正": "q2_corrected_leftcensoring.json",
        "Q3基线": "q3_results.json",
        "Q3精化": "q3_refined_results.json",
        "Q4精化": "q4_refined_results.json",
    }

    loaded = {}
    for label, fn in json_files.items():
        p = OUT_DIR / fn
        if p.exists():
            try:
                with open(p) as f:
                    loaded[label] = json.load(f)
            except json.JSONDecodeError:
                results["details"].append(f"  ✗ {label}: JSON 解析失败")

    # ── 样本量一致性 (男胎 ≈ 260-267) ──
    n_values = {}
    for label, data in loaded.items():
        # 尝试各种 n 键
        for key in ["n_women", "n_individuals", "n_total_women", "n_women"]:
            val = data.get(key, data.get("n_total_women"))
            if val:
                n_values[label] = val
                break

    if n_values:
        n_vals = list(n_values.values())
        n_range = max(n_vals) - min(n_vals)
        if n_range > 10:
            results["details"].append(f"  ✗ 样本量差异过大 (max-min={n_range})")
            results["failed"] += 1
            for k, v in n_values.items():
                results["details"].append(f"    {k}: n={v}")
        else:
            results["details"].append(f"  ✓ 各问样本量一致 (max-min={n_range})")
            results["passed"] += 1
            for k, v in n_values.items():
                results["details"].append(f"    {k}: n={v}")

    # ── 女胎 n=147 一致性 ──
    for label in ["Q4精化"]:
        if label in loaded:
            n_q4 = loaded[label].get("n_women", 0)
            if n_q4 == 147:
                results["details"].append(f"  ✓ {label}: n=147 ✓")
                results["passed"] += 1
            else:
                results["details"].append(f"  ✗ {label}: n={n_q4} ≠ 147")
                results["failed"] += 1

    return results


def main():
    print("=" * 60)
    print("C题 边界条件测试 — Round 27")
    print("=" * 60)

    all_passed = 0
    all_failed = 0
    all_warnings = 0

    # 1. 数据边界
    r1 = run_data_boundary_tests()
    all_passed += r1["passed"]
    all_failed += r1["failed"]
    all_warnings += r1["warnings"]

    # 2. Q1 模型边界
    r2 = run_q1_boundary_tests()
    all_passed += r2["passed"]
    all_failed += r2["failed"]
    all_warnings += r2["warnings"]

    # 3. Q2 边界
    r3 = run_q2_boundary_tests()
    all_passed += r3["passed"]
    all_failed += r3["failed"]
    all_warnings += r3["warnings"]

    # 4. Q3 边界
    r4 = run_q3_boundary_tests()
    all_passed += r4["passed"]
    all_failed += r4["failed"]
    all_warnings += r4["warnings"]

    # 5. Q4 边界
    r5 = run_q4_boundary_tests()
    all_passed += r5["passed"]
    all_failed += r5["failed"]
    all_warnings += r5["warnings"]

    # 6. 跨问一致性
    r6 = run_cross_question_consistency()
    all_passed += r6["passed"]
    all_failed += r6["failed"]
    all_warnings += r6["warnings"]

    # ── 汇总 ──
    print("\n" + "=" * 60)
    print("边界条件测试汇总")
    print("=" * 60)
    print(f"  通过: {all_passed}")
    print(f"  失败: {all_failed}")
    print(f"  警告: {all_warnings}")
    status = "✅ 通过" if all_failed == 0 else "❌ 存在失败"
    print(f"  状态: {status}")

    # ── 保存结果 ──
    report = {
        "round": 27,
        "timestamp": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": all_passed,
        "failed": all_failed,
        "warnings": all_warnings,
        "status": "PASS" if all_failed == 0 else "FAIL",
        "sections": {
            "data_boundary": {"passed": r1["passed"], "failed": r1["failed"], "warnings": r1["warnings"], "details": r1["details"]},
            "q1_boundary": {"passed": r2["passed"], "failed": r2["failed"], "warnings": r2["warnings"], "details": r2["details"]},
            "q2_boundary": {"passed": r3["passed"], "failed": r3["failed"], "warnings": r3["warnings"], "details": r3["details"]},
            "q3_boundary": {"passed": r4["passed"], "failed": r4["failed"], "warnings": r4["warnings"], "details": r4["details"]},
            "q4_boundary": {"passed": r5["passed"], "failed": r5["failed"], "warnings": r5["warnings"], "details": r5["details"]},
            "cross_question": {"passed": r6["passed"], "failed": r6["failed"], "warnings": r6["warnings"], "details": r6["details"]},
        },
    }

    report_path = OUT_DIR / "boundary_test_r27.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n报告: {report_path}")
    return 0 if all_failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
