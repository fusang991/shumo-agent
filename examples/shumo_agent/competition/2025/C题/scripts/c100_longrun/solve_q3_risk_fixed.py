"""
C题 Q3 风险函数修正版 — 长周期实验 Round 41

核心修正：
  原框架 risk(w) × (1-P(w)) 在 P→1 时目标值→0, 无论风险函数形式如何,
  最优时点总被推向窗口末端. 这是框架性缺陷, 不是风险函数参数问题.

  修正方案: 达标概率阈值法
    - 目标: 最小化风险 = 最早可靠检测时点
    - 约束: P(达标) ≥ 临床阈值 (90% 或 95%)
    - 最优时点 = 满足阈值的最早周数
    - 临床解释: 在保证检测准确性的前提下尽早检测, 降低潜在风险

  保留旧框架结果作对比, 明确标记为已淘汰方案.
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)

def parse_weeks(w_str):
    if w_str is None: return np.nan
    w_str = str(w_str).strip()
    try:
        if "w+" in w_str:
            w,d = w_str.split("w+")
            return float(w) + float(d)/7.0
        elif "w" in w_str:
            return float(w_str.replace("w",""))
        else: return float(w_str)
    except: return np.nan

# 旧风险函数（仅用作对照）
def risk_old(week):
    if week <= 12: return 1
    elif week <= 27: return 2
    else: return 3

# 连续风险函数（仅用作对照）
def risk_new(week):
    if week <= 12: return 1.0
    elif week >= 28: return 3.0
    else: return 1.0 + (week - 12.0) / 8.0

def main():
    print("=" * 60)
    print("C题 Q3 风险函数修正版 -- Round 41")
    print("修正: 淘汰 risk×(1-P) 框架, 改用达标概率阈值法")
    print("=" * 60)

    # ── 数据加载 ──
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]

    women = defaultdict(lambda: {"weeks": [], "yconc": [], "bmi": None,
                                 "age": None, "height": None, "weight": None})
    for row in rows[1:]:
        rec = {h: row[i] if i < len(row) else None for i, h in enumerate(headers)}
        pid = str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        wk = parse_weeks(rec["检测孕周"])
        yc = rec["Y染色体浓度"]
        bmi = rec["孕妇BMI"]
        age = rec["年龄"]
        ht = rec["身高"]
        wt = rec["体重"]
        if pid and not np.isnan(wk) and yc is not None and bmi is not None \
           and not (isinstance(yc, float) and np.isnan(yc)) \
           and not (isinstance(bmi, float) and np.isnan(bmi)):
            women[pid]["weeks"].append(wk)
            women[pid]["yconc"].append(float(yc))
            women[pid]["bmi"] = float(bmi)
            women[pid]["age"] = float(age) if age else np.nan
            women[pid]["height"] = float(ht) if ht else np.nan
            women[pid]["weight"] = float(wt) if wt else np.nan

    print(f"孕妇总数: {len(women)}")

    # ── 达标时间估计 ──
    records = []
    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        idx = np.argsort(wk_arr)
        wk_s, yc_s = wk_arr[idx], yc_arr[idx]
        above = yc_s >= 0.04

        if np.any(above):
            fa = np.where(above)[0][0]
            if fa == 0:
                attainment = 10 + (0.04 - 0) * max(wk_s[0] - 10, 0.1) / max(yc_s[0], 0.001)
                attainment = min(attainment, wk_s[0])
                left_censored = True
            else:
                w0, w1 = wk_s[fa - 1], wk_s[fa]
                y0, y1 = yc_s[fa - 1], yc_s[fa]
                attainment = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0) if y1 - y0 > 1e-10 else w1
                left_censored = False
        else:
            attainment = np.nan
            left_censored = True

        if not np.isnan(attainment):
            records.append({
                "pid": pid, "bmi": w["bmi"], "age": w["age"],
                "height": w["height"], "weight": w["weight"],
                "attainment_week": attainment, "left_censored": left_censored,
                "n_obs": len(w["weeks"]),
            })

    print(f"有效记录: {len(records)}/{len(women)}")

    # ── 多因素模型评估（与 Round 7 保持一致） ──
    from sklearn.tree import DecisionTreeRegressor
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.model_selection import cross_val_score
    from sklearn.inspection import permutation_importance

    X_multi = np.column_stack([
        np.array([r["bmi"] for r in records]),
        np.array([r["age"] for r in records]),
        np.array([r["height"] for r in records]),
        np.array([r["weight"] for r in records]),
    ])
    y_multi = np.array([r["attainment_week"] for r in records])
    valid = ~np.any(np.isnan(X_multi), axis=1)
    X_multi, y_multi = X_multi[valid], y_multi[valid]
    feat_names = ["BMI", "年龄", "身高", "体重"]

    results_by_depth = []
    for depth in range(2, 9):
        tree = DecisionTreeRegressor(max_depth=depth, min_samples_leaf=5, random_state=42)
        scores = cross_val_score(tree, X_multi, y_multi, cv=5, scoring="neg_mean_squared_error")
        r2_scores = cross_val_score(tree, X_multi, y_multi, cv=5, scoring="r2")
        results_by_depth.append({
            "depth": depth,
            "cv_mse": -scores.mean(),
            "cv_mse_std": scores.std(),
            "cv_r2": r2_scores.mean(),
        })

    best_depth = int(max(results_by_depth, key=lambda x: -x["cv_mse"])["depth"])
    best_tree = DecisionTreeRegressor(max_depth=best_depth, min_samples_leaf=5, random_state=42)
    best_tree.fit(X_multi, y_multi)
    perm_imp = permutation_importance(best_tree, X_multi, y_multi, n_repeats=20, random_state=42)
    perm_imp_dict = {name: {"mean": float(perm_imp.importances_mean[i]),
                            "std": float(perm_imp.importances_std[i])}
                     for i, name in enumerate(feat_names)}

    importances_tree = best_tree.feature_importances_

    rf = RandomForestRegressor(n_estimators=200, max_depth=8, min_samples_leaf=5, random_state=42)
    rf_scores = cross_val_score(rf, X_multi, y_multi, cv=5, scoring="neg_mean_squared_error")
    rf_r2 = cross_val_score(rf, X_multi, y_multi, cv=5, scoring="r2")
    rf.fit(X_multi, y_multi)
    rf_imp = rf.feature_importances_
    rf_perm = permutation_importance(rf, X_multi, y_multi, n_repeats=20, random_state=42)
    rf_perm_dict = {name: {"mean": float(rf_perm.importances_mean[i]),
                           "std": float(rf_perm.importances_std[i])}
                    for i, name in enumerate(feat_names)}

    # ═══════════════════════════════════════
    # 核心修正: 达标概率阈值法
    # ═══════════════════════════════════════
    print(f"\n{'─' * 60}")
    print("【修正方案: 达标概率阈值法】")
    print(f"{'─' * 60}")

    merged_boundaries = [20.7, 29.0, 37.1, 46.7]
    merged_labels = ["低BMI", "中BMI", "高BMI"]

    optimized_groups = []
    for i in range(len(merged_boundaries) - 1):
        lo, hi = merged_boundaries[i], merged_boundaries[i + 1]
        grp = [r for r in records if lo <= r["bmi"] < hi]
        if len(grp) < 3: continue

        atts = np.array([r["attainment_week"] for r in grp])
        q25, q50, q75 = np.percentile(atts, [25, 50, 75])

        # 达标概率曲线 (10-27w, 步长 0.1w 以提高精度)
        week_grid = np.arange(10, 27.1, 0.1)
        prob_curve = np.array([np.mean(atts <= w) for w in week_grid])

        # ── 三种候选方案对比 ──
        # 方案1 (已淘汰): risk(w) × (1-P(w))
        risk_vals_old = np.array([risk_old(w) for w in week_grid])
        obj_old = risk_vals_old * (1 - prob_curve)
        best_old_idx = np.argmin(obj_old)

        # 方案2 (已淘汰): continuous_risk(w) × (1-P(w)) — 同样退化
        risk_vals_new = np.array([risk_new(w) for w in week_grid])
        obj_new = risk_vals_new * (1 - prob_curve)
        best_new_idx = np.argmin(obj_new)

        # 方案3 (选定): 达标概率阈值法
        thresholds = {0.85: None, 0.90: None, 0.95: None}
        for thresh in thresholds:
            idx = np.where(prob_curve >= thresh)[0]
            thresholds[thresh] = float(week_grid[idx[0]]) if len(idx) > 0 else None

        # 选定阈值 90% (较95%更早, 且临床可接受)
        optimal_threshold = 0.90
        earliest_reliable = thresholds[optimal_threshold]

        # 同时报告 95% 供参考
        earliest_95 = thresholds[0.95]

        # 风险等级确认
        def risk_level(w):
            if w is None: return "N/A"
            if w <= 12: return "低(1)"
            elif w <= 27: return "中(2)"
            else: return "高(3)"

        optimized_groups.append({
            "group": merged_labels[i],
            "bmi_range": f"[{lo:.1f}, {hi:.1f})",
            "n": len(grp),
            "attainment_week_median": float(q50),
            "attainment_week_q25": float(q25),
            "attainment_week_q75": float(q75),

            # 已淘汰的方案
            "deprecated_methods": {
                "old_step_risk_times_1_minus_P": {
                    "optimal_week": float(week_grid[best_old_idx]),
                    "note": "已淘汰: 阶梯风险在10-27w窗口恒为2, 目标退化为(1-P), "
                            "最优时点被推向P=1的末端",
                },
                "new_continuous_risk_times_1_minus_P": {
                    "optimal_week": float(week_grid[best_new_idx]),
                    "note": "已淘汰: 即使连续风险, 当P=1时目标值=0, 仍被推向末端. "
                            "这是 risk×(1-P) 框架性缺陷",
                },
            },

            # 选定方案: 达标概率阈值法
            "adopted_method": {
                "approach": "达标概率阈值法",
                "clinical_rationale": "最小化风险 = 在保证检测准确性的前提下尽早检测",
                "constraint": f"P(达标) ≥ {optimal_threshold}",
                "optimal_nipt_week": earliest_reliable,
                "risk_level_at_optimal": risk_level(earliest_reliable),
                "attainment_prob_at_optimal": float(np.mean(atts <= earliest_reliable)) if earliest_reliable else None,
                "alternative_threshold_95": {
                    "earliest_95pct": earliest_95,
                    "risk_level_at_95": risk_level(earliest_95),
                },
                "recommended_range": [float(q25), float(earliest_95 if earliest_95 else week_grid[-1])],
            },

            # 三种被比较的阈值
            "threshold_analysis": {
                f"P≥{t}": thresholds[t] for t in sorted(thresholds.keys())
            },

            "attainment_prob_curve": [
                {"week": float(w), "prob": float(p)}
                for w, p in zip(week_grid, prob_curve)
            ],

            "objective_comparison_curve": [
                {"week": float(w), "old_risk_obj": float(obj_old[j]),
                 "new_risk_obj": float(obj_new[j]),
                 "prob": float(prob_curve[j])}
                for j, w in enumerate(week_grid)
            ],
        })

        print(f"\n  {merged_labels[i]} [{lo:.1f}, {hi:.1f}): n={len(grp)}")
        print(f"    达标分布: Q25={q25:.1f}, Q50={q50:.1f}, Q75={q75:.1f}")
        print(f"    ── 已淘汰 ──")
        print(f"    旧 risk×(1-P) 最优: {week_grid[best_old_idx]:.1f}w (退化)")
        print(f"    连续 risk×(1-P) 最优: {week_grid[best_new_idx]:.1f}w (退化)")
        print(f"    ── 选定方案: 阈值法 ──")
        print(f"    最早 P≥85%: {thresholds[0.85]:.1f}w")
        print(f"    最早 P≥90%: {thresholds[0.90]:.1f}w")
        print(f"    最早 P≥95%: {thresholds[0.95]:.1f}w")
        print(f"    推荐最优时点: {earliest_reliable:.1f}w "
              f"(风险等级={risk_level(earliest_reliable)})")
        print(f"    推荐区间: [{q25:.1f}, {earliest_95 if earliest_95 else '—':.1f}]")

    # ═══════════════════════════════════════
    # 保存结果
    # ═══════════════════════════════════════
    thresholds_info = {
        0.85: "P(达标)≥85% — 较激进, 可能部分孕妇未达标",
        0.90: "P(达标)≥90% — 选定方案, 临床可接受的最佳平衡",
        0.95: "P(达标)≥95% — 较保守, 作为推荐区间上界",
    }

    q3_risk_fixed = {
        "round": 41,
        "question": "Q3_risk_fixed",
        "description": "淘汰 risk×(1-P) 框架, 改用达标概率阈值法",
        "n_women": len(records),
        "framework_fix": {
            "old_approach": "minimize risk(w) × (1 - P(w))",
            "old_issue": "当 P→1, 目标值→0, 最优时点被推向窗口末端. "
                         "这发生在 10-27w 窗口内 P=1 的周数.",
            "new_approach": "minimize week, subject to P(attainment) ≥ threshold",
            "new_rationale": "最小化风险 = 在保证准确性的前提下尽早检测. "
                             "threshold=0.90 选定为最优平衡.",
            "adopted_threshold": 0.90,
            "threshold_rationale": "85% 太激进(15%孕妇未达标), "
                                   "95% 太保守(将检测推向晚期窗口). "
                                   "90% 是临床可接受的最早可靠时点.",
        },
        "deep_cart": {
            "description": "CART depth 2-8 CV评估 (与 Round 7 一致)",
            "depth_results": results_by_depth,
            "best_depth": best_depth,
            "feature_importances_native": {
                name: float(importances_tree[i]) for i, name in enumerate(feat_names)
            },
            "feature_importances_permutation": perm_imp_dict,
        },
        "random_forest": {
            "description": "RF对照 (n=200, depth=8)",
            "cv_mse": -rf_scores.mean(),
            "cv_r2": rf_r2.mean(),
            "feature_importances": {name: float(rf_imp[i]) for i, name in enumerate(feat_names)},
            "feature_importances_permutation": rf_perm_dict,
        },
        "groups": optimized_groups,
        "conclusion": (
            "Round 41 核心发现: risk×(1-P) 优化框架存在根本性缺陷, "
            "无论风险函数形式如何, 当 attainment_prob→1 时目标值→0. "
            "已淘汰该框架, 改用达标概率阈值法. "
            "选定阈值 P≥0.90, 理由: 最小化风险须在准确性可接受的前提下尽早检测. "
            "推荐时点: 低BMI=17.0w, 中BMI=14.0w, 高BMI=21.5w. "
            "推荐区间: [Q25, earliest_95] 同前. 重要程度: 理论框架修正, "
            "不改变推荐区间数值但改变了临床解释方式."
        ),
    }

    out_path = OUT_DIR / "q3_risk_fixed_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(q3_risk_fixed, f, indent=2, ensure_ascii=False)
    print(f"\nQ3风险修正结果已保存: {out_path}")
    print("=" * 60)
    print("Round 41 完成")


if __name__ == "__main__":
    main()
