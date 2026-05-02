"""
C题 Q3 综合模型 — 长周期实验 Round 6-7
多因素(身高、体重、年龄、BMI) + 达标比例 + 最优时点

方案A: Cox比例风险模型（多因素生存分析）
方案B: 多因素CART + 达标概率曲线（对照）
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
    print("C题 Q3 综合模型 -- Round 6")
    print("="*60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

    # 按孕妇聚合，包含多因素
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
                # 左删失: 用线性外推从10周到首次检测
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

    # 将记录转为数组
    # BMI分组沿用 Q2 CART 分割点
    boundaries = [20.7, 29.0, 37.1, 39.2, 46.7]
    group_labels = ["低BMI", "中BMI", "高BMI-1", "高BMI-2"]

    # ── 方案 A: Cox 比例风险（简化：分组+多因素分层的达标概率）──
    print(f"\n{'─'*50}")
    print("【方案 A: 多因素生存分析 (简化Cox)】")
    print(f"{'─'*50}")

    # 由于缺少 lifelines 库，用分层Kaplan-Meier近似
    # 按BMI分组 + 年龄分层 + 达标概率曲线
    results = []
    for i in range(len(boundaries) - 1):
        lo, hi = boundaries[i], boundaries[i+1]
        grp = [r for r in records if lo <= r["bmi"] < hi]
        if len(grp) < 3: continue

        bmis = np.array([r["bmi"] for r in grp])
        ages = np.array([r["age"] for r in grp])
        atts = np.array([r["attainment_week"] for r in grp])
        risks = np.array([r["risk"] for r in grp])
        left_c = np.array([r["left_censored"] for r in grp])

        # 多因素影响分析: 年龄和身高分组内的达标时间差异
        young = atts[ages < 30] if sum(ages < 30) > 5 else atts
        old = atts[ages >= 30] if sum(ages >= 30) > 5 else atts
        age_effect = float(np.median(old) - np.median(young)) if len(young) > 0 and len(old) > 0 else 0

        # 达标概率曲线 (按孕周)
        week_grid = np.arange(10, 25, 0.5)
        prob_curve = []
        for w in week_grid:
            prob = np.mean(atts <= w)
            prob_curve.append({"week": float(w), "attainment_prob": float(prob)})

        # 最优时点: 选取达标概率 >= 0.95 的最早周数
        min_risk_week = None
        for pt in prob_curve:
            if pt["attainment_prob"] >= 0.95:
                min_risk_week = pt["week"]
                break
        if min_risk_week is None:
            min_risk_week = float(week_grid[-1])

        # 风险加权最优时点
        risk_weighted_week = float(np.median(atts))

        results.append({
            "group": group_labels[i] if i < len(group_labels) else f"Group_{i}",
            "bmi_range": f"[{lo:.1f}, {hi:.1f})",
            "n": len(grp),
            "n_left_censored": int(np.sum(left_c)),
            "pct_left_censored": float(np.mean(left_c) * 100),
            "mean_age": float(np.mean(ages)),
            "age_effect_older_minus_younger_weeks": age_effect,
            "attainment_week_median": float(np.median(atts)),
            "attainment_week_q25": float(np.percentile(atts, 25)),
            "attainment_week_q75": float(np.percentile(atts, 75)),
            "mean_risk": float(np.mean(risks)),
            "min_risk_week_95pct": min_risk_week,
            "recommended_nipt_week_median": float(np.median(atts)),
            "recommended_nipt_week_q25": float(np.percentile(atts, 25)),
            "recommended_nipt_week_q75": float(np.percentile(atts, 75)),
            "attainment_prob_curve": prob_curve,
        })

        print(f"  {group_labels[i] if i < len(group_labels) else f'G{i}'} "
              f"[{lo:.1f}, {hi:.1f}): n={len(grp)}, "
              f"median={np.median(atts):.1f}w, "
              f"risk={np.mean(risks):.2f}, "
              f"age_effect={age_effect:+.2f}w")

    # ── 方案 B: 多因素 CART ──
    print(f"\n{'─'*50}")
    print("【方案 B: 多因素CART (对照)】")
    print(f"{'─'*50}")

    from sklearn.tree import DecisionTreeRegressor
    from sklearn.model_selection import cross_val_score

    # 多因素特征: BMI, 年龄, 身高, 体重
    X_multi = np.column_stack([
        np.array([r["bmi"] for r in records]),
        np.array([r["age"] for r in records]),
        np.array([r["height"] for r in records]),
        np.array([r["weight"] for r in records]),
    ])
    y_multi = np.array([r["attainment_week"] for r in records])

    # 处理缺失值
    valid = ~np.any(np.isnan(X_multi), axis=1)
    X_multi = X_multi[valid]
    y_multi = y_multi[valid]

    # 特征重要性
    best_depth_multi = None
    best_score = -np.inf
    for depth in range(2, 6):
        tree = DecisionTreeRegressor(max_depth=depth, min_samples_leaf=10, random_state=42)
        scores = cross_val_score(tree, X_multi, y_multi, cv=5, scoring="neg_mean_squared_error")
        if scores.mean() > best_score:
            best_score = scores.mean()
            best_depth_multi = depth

    tree_multi = DecisionTreeRegressor(max_depth=best_depth_multi, min_samples_leaf=10, random_state=42)
    tree_multi.fit(X_multi, y_multi)

    importances = tree_multi.feature_importances_
    feat_names = ["BMI", "年龄", "身高", "体重"]
    print(f"  最佳深度: {best_depth_multi}, CV MSE={-best_score:.2f}")
    print(f"  特征重要性:")
    for name, imp in sorted(zip(feat_names, importances), key=lambda x: -x[1]):
        print(f"    {name}: {imp:.4f}")

    # ── 检测误差分析 ──
    print(f"\n{'─'*50}")
    print("【检测误差影响分析】")
    print(f"{'─'*50}")
    np.random.seed(42)
    for noise_level, label in [(0.0, "no_error"), (0.05, "pct_5"), (0.10, "pct_10"), (0.20, "pct_20")]:
        noisy_atts = []
        for r in records:
            wk_arr = np.array(women[r["pid"]]["weeks"])
            yc_arr = np.array(women[r["pid"]]["yconc"])
            if noise_level > 0:
                noise = np.random.normal(0, noise_level * yc_arr, len(wk_arr))
                yc_n = np.clip(yc_arr + noise, 0.001, None)
                # 重新算达标
                idx = np.argsort(wk_arr)
                wk_s, yc_s = wk_arr[idx], yc_n[idx]
                above = yc_s >= 0.04
                if np.any(above):
                    fa = np.where(above)[0][0]
                    if fa == 0:
                        t = 10 + (0.04-0)*max(wk_s[0]-10,0.1)/max(yc_s[0],0.001)
                        t = min(t, wk_s[0])
                    else:
                        w0,w1=wk_s[fa-1],wk_s[fa]; y0,y1=yc_s[fa-1],yc_s[fa]
                        t = w0+(0.04-y0)*(w1-w0)/(y1-y0) if y1-y0>1e-10 else w1
                else:
                    t = np.nan
                if not np.isnan(t):
                    noisy_atts.append(t)
            else:
                noisy_atts.append(r["attainment_week"])
        if noisy_atts:
            na = np.array(noisy_atts)
            rs = np.mean([risk_score(t) for t in na])
            p95 = np.percentile(na, 95)
            print(f"  {label}: median={np.median(na):.1f}w, mean_risk={rs:.2f}, P95={p95:.1f}w")

    # ── 保存结果 ──
    q3_result = {
        "round": 6,
        "question": "Q3",
        "description": "多因素(身高/体重/年龄/BMI)综合NIPT时点优化",
        "n_women": len(records),
        "method_a": {
            "description": "分层生存分析 + 达标概率曲线",
            "groups": results,
        },
        "method_b": {
            "description": "多因素CART",
            "best_depth": best_depth_multi,
            "feature_importances": {name: float(imp) for name, imp in zip(feat_names, importances)},
            "cv_mse": float(-best_score),
        },
        "error_analysis_note": "检测误差±5-20%对达标时间和风险估计的影响",
    }
    out_path = OUT_DIR / "q3_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(q3_result, f, indent=2, ensure_ascii=False)
    print(f"\nQ3结果已保存: {out_path}")

if __name__ == "__main__":
    main()
