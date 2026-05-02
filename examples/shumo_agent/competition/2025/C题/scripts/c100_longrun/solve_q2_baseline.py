"""
C题 Q2 基线模型 — 长周期实验 Round 4
男胎孕妇 BMI 分组与最佳 NIPT 时点

目标：
  1. 对男胎 BMI 进行合理分组
  2. 给出每组 BMI 区间和最佳 NIPT 时点
  3. 使得潜在风险最小
  4. 分析检测误差影响

方案 A: CART 决策树分组 + 阶梯风险
方案 B: 临床经验分组 + 阶梯风险 (对照)
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl
from sklearn.tree import DecisionTreeRegressor
from sklearn.model_selection import cross_val_score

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
    """阶梯风险函数"""
    if week <= 12: return 1    # 早期 -- 风险较低
    elif week <= 27: return 2  # 中期 -- 风险高
    else: return 3             # 晚期 -- 风险极高

def find_earliest_threshold_time(weeks_array, yconc_array, threshold=0.04):
    """对一组观测找最早达标时间（线性插值）"""
    idx = np.argsort(weeks_array)
    wk_sorted = weeks_array[idx]
    yc_sorted = yconc_array[idx]
    above = yc_sorted >= threshold
    if np.any(above):
        first_above = np.where(above)[0][0]
        if first_above == 0:
            return wk_sorted[0]
        w0, w1 = wk_sorted[first_above - 1], wk_sorted[first_above]
        y0, y1 = yc_sorted[first_above - 1], yc_sorted[first_above]
        if y1 - y0 != 0:
            t = w0 + (threshold - y0) * (w1 - w0) / (y1 - y0)
            return max(t, 10)
    return np.nan

def main():
    print("="*60)
    print("C题 Q2 基线模型 -- Round 4")
    print("="*60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

    # 按孕妇聚合
    women = defaultdict(lambda: {"weeks": [], "yconc": [], "bmi": None})
    for row in rows[1:]:
        rec = {h: row[i] if i < len(row) else None for i, h in enumerate(headers)}
        pid = str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        wk = parse_weeks(rec["检测孕周"])
        yc = rec["Y染色体浓度"]
        bmi = rec["孕妇BMI"]
        if pid and not np.isnan(wk) and yc is not None and bmi is not None \
           and not (isinstance(yc,float) and np.isnan(yc)) \
           and not (isinstance(bmi,float) and np.isnan(bmi)):
            women[pid]["weeks"].append(wk)
            women[pid]["yconc"].append(float(yc))
            women[pid]["bmi"] = float(bmi)

    # 为每个孕妇估计最早达标时间
    target_data = []
    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        t = find_earliest_threshold_time(wk_arr, yc_arr)
        if not np.isnan(t):
            target_data.append({
                "pid": pid, "bmi": w["bmi"],
                "达标周": t, "风险": risk_score(t),
                "n_obs": len(w["weeks"]),
            })

    print(f"有效孕妇: {len(target_data)}/{len(women)}")
    target_arr = np.array([d["达标周"] for d in target_data])
    bmi_arr = np.array([d["bmi"] for d in target_data])
    risk_arr = np.array([d["风险"] for d in target_data])
    print(f"达标时间: [{target_arr.min():.1f}, {target_arr.max():.1f}]周, "
          f"中位数={np.median(target_arr):.1f}周")
    print(f"BMI范围: [{bmi_arr.min():.1f}, {bmi_arr.max():.1f}]")

    # ── 方案 A: CART 决策树分组 ──
    print(f"\n{'─'*50}")
    print("【方案 A: CART 决策树分组】")
    print(f"{'─'*50}")

    X = bmi_arr.reshape(-1, 1)
    y = target_arr

    best_depth = None
    best_score = -np.inf
    for depth in range(2, 7):
        tree = DecisionTreeRegressor(max_depth=depth, min_samples_leaf=10, random_state=42)
        scores = cross_val_score(tree, X, y, cv=5, scoring="neg_mean_squared_error")
        score = scores.mean()
        if score > best_score:
            best_score = score
            best_depth = depth

    print(f"  最佳树深度: {best_depth} (CV MSE={-best_score:.2f})")

    cart = DecisionTreeRegressor(max_depth=best_depth, min_samples_leaf=10, random_state=42)
    cart.fit(X, y)

    thresholds = []
    for i in range(cart.tree_.node_count):
        if cart.tree_.feature[i] >= 0:
            thresholds.append(cart.tree_.threshold[i])
    thresholds = sorted(set(round(t, 1) for t in thresholds))
    print(f"  CART 分割点 (BMI): {thresholds}")

    # 构建组
    boundaries = [bmi_arr.min()] + thresholds + [bmi_arr.max() + 1]
    cart_groups = []
    for i in range(len(boundaries) - 1):
        lo, hi = boundaries[i], boundaries[i+1]
        mask = (bmi_arr >= lo) & (bmi_arr < hi)
        if mask.sum() < 3: continue
        gt = target_arr[mask]
        opt = np.median(gt)
        risks = [risk_score(t) for t in gt]
        avg_r = np.mean(risks)
        cart_groups.append({
            "bmi_range": f"[{lo:.1f}, {hi:.1f})",
            "bmi_low": float(lo), "bmi_high": float(hi),
            "n": int(mask.sum()),
            "target_median": float(opt),
            "target_mean": float(gt.mean()),
            "target_std": float(gt.std()),
            "avg_risk": float(avg_r),
            "recommended_nipt_week": float(round(opt, 1)),
        })
        print(f"  BMI [{lo:.1f}, {hi:.1f}): n={int(mask.sum())}, "
              f"达标={opt:.1f}+-{gt.std():.1f}周, 风险={avg_r:.2f}")

    # ── 方案 B: 临床经验分组 ──
    print(f"\n{'─'*50}")
    print("【方案 B: 临床经验分组 (对照)】")
    print(f"{'─'*50}")

    clin_bounds = [20, 24, 28, 32, 36, 40]
    clin_bounds = [b for b in clin_bounds if b >= bmi_arr.min() and b <= bmi_arr.max()]
    clin_bounds = [bmi_arr.min()] + clin_bounds + [bmi_arr.max() + 1]

    clin_groups = []
    for i in range(len(clin_bounds) - 1):
        lo, hi = clin_bounds[i], clin_bounds[i+1]
        if hi - lo < 2: continue
        mask = (bmi_arr >= lo) & (bmi_arr < hi)
        if mask.sum() < 3: continue
        gt = target_arr[mask]
        opt = np.median(gt)
        risks = [risk_score(t) for t in gt]
        avg_r = np.mean(risks)
        clin_groups.append({
            "bmi_range": f"[{lo:.1f}, {hi:.1f})",
            "bmi_low": float(lo), "bmi_high": float(hi),
            "n": int(mask.sum()),
            "target_median": float(opt),
            "target_mean": float(gt.mean()),
            "target_std": float(gt.std()),
            "avg_risk": float(avg_r),
            "recommended_nipt_week": float(round(opt, 1)),
        })
        print(f"  BMI [{lo:.1f}, {hi:.1f}): n={int(mask.sum())}, "
              f"达标={opt:.1f}+-{gt.std():.1f}周, 风险={avg_r:.2f}")

    # ── 方案比较 ──
    print(f"\n{'─'*50}")
    print("【方案比较】")
    print(f"{'─'*50}")
    cart_risk = np.mean([g["avg_risk"] for g in cart_groups]) if cart_groups else 999
    clin_risk = np.mean([g["avg_risk"] for g in clin_groups]) if clin_groups else 999
    print(f"  方案A (CART) 平均风险: {cart_risk:.3f}")
    print(f"  方案B (临床) 平均风险: {clin_risk:.3f}")

    # ── 检测误差分析 ──
    print(f"\n{'─'*50}")
    print("【检测误差影响分析】")
    print(f"{'─'*50}")
    noise_results = {}
    for noise_level, label in [(0.00, "no_error"), (0.05, "pct_5"), (0.10, "pct_10"), (0.20, "pct_20")]:
        noisy_times = []
        for d in target_data:
            wk_arr = np.array(women[d["pid"]]["weeks"])
            yc_arr = np.array(women[d["pid"]]["yconc"])
            if noise_level > 0:
                noise = np.random.normal(0, noise_level * yc_arr, size=len(wk_arr))
                yc_arr_noisy = np.clip(yc_arr + noise, 0.005, None)
                t = find_earliest_threshold_time(wk_arr, yc_arr_noisy)
            else:
                t = d["达标周"]
            if not np.isnan(t):
                noisy_times.append(t)
        if noisy_times:
            nt = np.array(noisy_times)
            rs = [risk_score(t) for t in nt]
            print(f"  {label}: median达标={np.median(nt):.1f}周, "
                  f"avg风险={np.mean(rs):.2f}, "
                  f"达标率={len(nt)/len(target_data)*100:.1f}%")
            noise_results[label] = {
                "median_weeks": float(np.median(nt)),
                "mean_risk": float(np.mean(rs)),
                "attainment_rate": float(len(nt)/len(target_data)),
            }

    # ── 保存结果 ──
    result = {
        "round": 4,
        "n_women": len(target_data),
        "方案A_CART": {
            "best_depth": best_depth,
            "thresholds": thresholds,
            "groups": cart_groups,
            "avg_risk": float(cart_risk),
        },
        "方案B_临床分组": {
            "groups": clin_groups,
            "avg_risk": float(clin_risk),
        },
        "noise_analysis": noise_results,
    }
    out_path = OUT_DIR / "q2_baseline_comparison.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")

if __name__ == "__main__":
    np.random.seed(42)
    main()
