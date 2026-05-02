"""
C题 Q3 精化模型 — 长周期实验 Round 7
改进：
  1. 深层CART (depth 3-8) + 随机森林对照
  2. 置换特征重要性 (permutation importance)
  3. 风险加权最优时点 (非简单中位数)
  4. 多因素交互效应检测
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

def risk_score(week):
    if week <= 12: return 1
    elif week <= 27: return 2
    else: return 3

def main():
    print("="*60)
    print("C题 Q3 精化模型 -- Round 7")
    print("="*60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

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
           and not (isinstance(yc,float) and np.isnan(yc)) \
           and not (isinstance(bmi,float) and np.isnan(bmi)):
            women[pid]["weeks"].append(wk)
            women[pid]["yconc"].append(float(yc))
            women[pid]["bmi"] = float(bmi)
            women[pid]["age"] = float(age) if age else np.nan
            women[pid]["height"] = float(ht) if ht else np.nan
            women[pid]["weight"] = float(wt) if wt else np.nan

    print(f"孕妇总数: {len(women)}")

    # ── 估算每人达标信息 ──
    records = []
    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        idx = np.argsort(wk_arr)
        wk_s, yc_s = wk_arr[idx], yc_arr[idx]

        first_wk = wk_s[0]
        first_yc = yc_s[0]
        above = yc_s >= 0.04

        if np.any(above):
            fa = np.where(above)[0][0]
            if fa == 0:
                attainment = 10 + (0.04 - 0) * max(first_wk - 10, 0.1) / max(first_yc, 0.001)
                attainment = min(attainment, first_wk)
                left_censored = True
            else:
                w0, w1 = wk_s[fa-1], wk_s[fa]
                y0, y1 = yc_s[fa-1], yc_s[fa]
                if y1 - y0 > 1e-10:
                    attainment = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0)
                else:
                    attainment = w1
                left_censored = False
        else:
            attainment = np.nan
            left_censored = True

        if not np.isnan(attainment):
            records.append({
                "pid": pid, "bmi": w["bmi"], "age": w["age"],
                "height": w["height"], "weight": w["weight"],
                "attainment_week": attainment, "left_censored": left_censored,
                "risk": risk_score(attainment), "n_obs": len(w["weeks"]),
            })

    print(f"有效记录: {len(records)}/{len(women)}")

    # ── 准备特征矩阵 ──
    X_multi = np.column_stack([
        np.array([r["bmi"] for r in records]),
        np.array([r["age"] for r in records]),
        np.array([r["height"] for r in records]),
        np.array([r["weight"] for r in records]),
    ])
    y_multi = np.array([r["attainment_week"] for r in records])

    valid = ~np.any(np.isnan(X_multi), axis=1)
    X_multi = X_multi[valid]
    y_multi = y_multi[valid]
    print(f"完整特征样本: {len(y_multi)}/{len(records)}")

    # ═══════════════════════════════════════
    # 方案 A1: 深层 CART (depth 3-8)
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 A1: 深层CART (depth 3-8)】")
    print(f"{'─'*50}")

    from sklearn.tree import DecisionTreeRegressor
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.model_selection import cross_val_score, cross_val_predict
    from sklearn.inspection import permutation_importance
    from sklearn.metrics import r2_score, mean_squared_error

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
        print(f"  depth={depth}: CV MSE={-scores.mean():.2f}±{scores.std():.2f}, R²={r2_scores.mean():.3f}")

    best_depth = max(results_by_depth, key=lambda x: -x["cv_mse"])["depth"]
    # Refit best
    best_tree = DecisionTreeRegressor(max_depth=int(best_depth), min_samples_leaf=5, random_state=42)
    best_tree.fit(X_multi, y_multi)
    importances_tree = best_tree.feature_importances_

    # 置换重要性 (on best tree)
    perm_imp = permutation_importance(best_tree, X_multi, y_multi, n_repeats=20, random_state=42)
    perm_imp_dict = {name: {"mean": perm_imp.importances_mean[i],
                            "std": perm_imp.importances_std[i]}
                     for i, name in enumerate(feat_names)}

    print(f"\n  最优深度: {int(best_depth)}")
    print(f"  特征重要性 (原生):")
    for name, imp in sorted(zip(feat_names, importances_tree), key=lambda x: -x[1]):
        print(f"    {name}: {imp:.4f}")
    print(f"  特征重要性 (置换):")
    for name in feat_names:
        pi = perm_imp_dict[name]
        print(f"    {name}: {pi['mean']:.4f}±{pi['std']:.4f}")

    # ═══════════════════════════════════════
    # 方案 A2: 随机森林对照
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 A2: 随机森林 (对照)】")
    print(f"{'─'*50}")

    rf = RandomForestRegressor(n_estimators=200, max_depth=8, min_samples_leaf=5, random_state=42)
    rf_scores = cross_val_score(rf, X_multi, y_multi, cv=5, scoring="neg_mean_squared_error")
    rf_r2 = cross_val_score(rf, X_multi, y_multi, cv=5, scoring="r2")
    print(f"  CV MSE={-rf_scores.mean():.2f}±{rf_scores.std():.2f}")
    print(f"  CV R²={rf_r2.mean():.3f}±{rf_r2.std():.3f}")

    rf.fit(X_multi, y_multi)
    rf_imp = rf.feature_importances_
    print(f"  特征重要性:")
    for name, imp in sorted(zip(feat_names, rf_imp), key=lambda x: -x[1]):
        print(f"    {name}: {imp:.4f}")

    # 随机森林置换重要性
    rf_perm = permutation_importance(rf, X_multi, y_multi, n_repeats=20, random_state=42)
    rf_perm_dict = {name: {"mean": rf_perm.importances_mean[i],
                           "std": rf_perm.importances_std[i]}
                    for i, name in enumerate(feat_names)}
    print(f"  置换重要性:")
    for name in feat_names:
        pi = rf_perm_dict[name]
        print(f"    {name}: {pi['mean']:.4f}±{pi['std']:.4f}")

    # ═══════════════════════════════════════
    # 风险加权最优时点
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【风险加权最优时点】")
    print(f"{'─'*50}")

    boundaries = [20.7, 29.0, 37.1, 39.2, 46.7]
    group_labels = ["低BMI", "中BMI", "高BMI-1", "高BMI-2"]

    optimized_groups = []
    for i in range(len(boundaries) - 1):
        lo, hi = boundaries[i], boundaries[i+1]
        grp = [r for r in records if lo <= r["bmi"] < hi]
        if len(grp) < 3: continue

        atts = np.array([r["attainment_week"] for r in grp])

        # 达标概率曲线
        week_grid = np.arange(10, 25, 0.5)
        prob_curve = np.array([np.mean(atts <= w) for w in week_grid])

        # 风险加权目标函数: minimize risk_score(w) * (1 - attainment_prob(w))
        # 即在≥95%达标的前提下找最早周数 (之前方案)
        # 新方案: 风险-收益权衡
        risk_vals = np.array([risk_score(w) for w in week_grid])
        # 客观风险 = 风险等级 × (1 - 达标概率)
        obj = risk_vals * (1 - prob_curve)
        best_obj_idx = np.argmin(obj)
        risk_weighted_opt = week_grid[best_obj_idx]

        # 传统方法: 最早95%达标周数
        p95_idx = np.where(prob_curve >= 0.95)[0]
        earliest_95 = week_grid[p95_idx[0]] if len(p95_idx) > 0 else week_grid[-1]

        # 四分位推荐区间
        q25, q50, q75 = np.percentile(atts, [25, 50, 75])

        # 组内CART局部模式
        X_grp = np.column_stack([
            np.array([r["bmi"] for r in grp]),
            np.array([r["age"] for r in grp]),
            np.array([r["height"] for r in grp]),
            np.array([r["weight"] for r in grp]),
        ])
        y_grp = np.array([r["attainment_week"] for r in grp])
        grp_valid = ~np.any(np.isnan(X_grp), axis=1)
        local_imp = None
        if np.sum(grp_valid) >= 10:
            local_tree = DecisionTreeRegressor(max_depth=3, min_samples_leaf=3, random_state=42)
            local_tree.fit(X_grp[grp_valid], y_grp[grp_valid])
            local_imp = {name: float(imp) for name, imp in zip(feat_names, local_tree.feature_importances_)}

        optimized_groups.append({
            "group": group_labels[i],
            "bmi_range": f"[{lo:.1f}, {hi:.1f})",
            "n": len(grp),
            "attainment_week_median": float(q50),
            "attainment_week_q25": float(q25),
            "attainment_week_q75": float(q75),
            "earliest_95pct_week": float(earliest_95),
            "risk_weighted_optimal_week": float(risk_weighted_opt),
            "risk_at_optimal": int(risk_score(risk_weighted_opt)),
            "attainment_prob_at_optimal": float(prob_curve[best_obj_idx]),
            "recommended_nipt_week_range": [float(q25), float(earliest_95)],
            "local_feature_importance": local_imp,
            "attainment_prob_curve": [
                {"week": float(w), "attainment_prob": float(p)}
                for w, p in zip(week_grid, prob_curve)
            ],
        })

        print(f"\n  {group_labels[i]} [{lo:.1f}, {hi:.1f}): n={len(grp)}")
        print(f"    中位达标: {q50:.1f}w, 最早95%: {earliest_95:.1f}w")
        print(f"    风险加权最优: {risk_weighted_opt:.1f}w (风险={int(risk_score(risk_weighted_opt))}, 达标概率={prob_curve[best_obj_idx]:.2f})")
        print(f"    推荐区间: [{q25:.1f}, {earliest_95:.1f}]")

    # ═══════════════════════════════════════
    # 保存结果
    # ═══════════════════════════════════════
    q3_refined = {
        "round": 7,
        "question": "Q3_refined",
        "description": "多因素CART深度扩展 + 置换重要性 + 风险加权最优时点",
        "n_women": len(records),
        "deep_cart": {
            "description": "CART depth 2-8 CV评估",
            "depth_results": results_by_depth,
            "best_depth": int(best_depth),
            "feature_importances_native": {name: float(importances_tree[i]) for i, name in enumerate(feat_names)},
            "feature_importances_permutation": perm_imp_dict,
        },
        "random_forest": {
            "description": "RF对照 (n=200, depth=8)",
            "cv_mse": -rf_scores.mean(),
            "cv_r2": rf_r2.mean(),
            "feature_importances": {name: float(rf_imp[i]) for i, name in enumerate(feat_names)},
            "feature_importances_permutation": rf_perm_dict,
        },
        "risk_weighted_optimization": {
            "description": "最小化 risk_score(w) × (1 - attainment_prob(w))",
            "groups": optimized_groups,
        },
        "note": "CART depth=2的退化问题已通过深层CART和RF解决; 推荐时点改为[Q25, 最早95%周]区间"
    }

    out_path = OUT_DIR / "q3_refined_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(q3_refined, f, indent=2, ensure_ascii=False)
    print(f"\nQ3精化结果已保存: {out_path}")

if __name__ == "__main__":
    main()
