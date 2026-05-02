"""
C题 Q1 基线模型 — 长周期实验 Round 1
胎儿 Y 染色体浓度与孕周数和 BMI 的相关特性分析

模型方案：
  A) 混合效应模型 (推荐): Y浓度 ~ 孕周 + BMI + (1|孕妇ID)
  B) 普通线性回归对照: Y浓度 ~ 孕周 + BMI + 孕周²

输出：
  - q1_baseline_comparison.json: 模型比较结果
  - 控制台打印显著性检验和模型诊断
"""
import json
import sys
from pathlib import Path

import numpy as np
import openpyxl

# ── 路径 ──
C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── 辅助 ──
def parse_weeks(w_str):
    if w_str is None:
        return np.nan
    w_str = str(w_str).strip()
    try:
        if "w+" in w_str:
            w, d = w_str.split("w+")
            return float(w) + float(d) / 7.0
        elif "w" in w_str:
            return float(w_str.replace("w", ""))
        else:
            return float(w_str)
    except (ValueError, TypeError):
        return np.nan

def load_sheet_data(ws):
    """加载工作表为列字典"""
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {}, 0
    headers = [str(h) if h is not None else f"col_{i}" for i, h in enumerate(rows[0])]
    data = {h: [] for h in headers}
    for row in rows[1:]:
        for i, h in enumerate(headers):
            data[h].append(row[i] if i < len(row) else None)
    return data, len(rows) - 1

def main():
    print("=" * 60)
    print("C题 Q1 基线模型 — Round 1")
    print("=" * 60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    data, n = load_sheet_data(ws)
    print(f"加载 {n} 条男胎检测记录")

    # ── 找列 ──
    def find_col(keywords):
        for k in data:
            if any(kw in k for kw in keywords):
                return k
        return None

    col_weeks = find_col(["孕周"])
    col_bmi = find_col(["BMI"])
    col_yconc = find_col(["Y染色体浓度"])
    col_pid = find_col(["孕妇代码"])
    col_age = find_col(["年龄"])
    col_height = find_col(["身高"])
    col_weight = find_col(["体重"])

    print(f"  孕周列: {col_weeks}")
    print(f"  BMI列: {col_bmi}")
    print(f"  Y浓度列: {col_yconc}")
    print(f"  孕妇代码列: {col_pid}")

    # ── 构建建模数据集（男胎）──
    X_weeks, X_bmi, X_age, X_height, X_weight, Y_conc, pids = [], [], [], [], [], [], []
    for i in range(n):
        w = parse_weeks(data[col_weeks][i])
        b = data[col_bmi][i]
        y = data[col_yconc][i]
        pid = data[col_pid][i]
        age = data[col_age][i]
        h = data[col_height][i]
        wt = data[col_weight][i]

        valid = (not np.isnan(w) and b is not None and y is not None
                 and not (isinstance(b, float) and np.isnan(b))
                 and not (isinstance(y, float) and np.isnan(y)))
        if valid:
            X_weeks.append(w)
            X_bmi.append(float(b))
            Y_conc.append(float(y))
            pids.append(str(pid))
            X_age.append(float(age) if age is not None and not (isinstance(age, float) and np.isnan(age)) else np.nan)
            X_height.append(float(h) if h is not None and not (isinstance(h, float) and np.isnan(h)) else np.nan)
            X_weight.append(float(wt) if wt is not None and not (isinstance(wt, float) and np.isnan(wt)) else np.nan)

    X_w = np.array(X_weeks)
    X_b = np.array(X_bmi)
    Y = np.array(Y_conc)
    N = len(Y)

    print(f"有效样本量: {N}")
    print(f"Y 浓度范围: [{Y.min():.6f}, {Y.max():.6f}], 均值={Y.mean():.6f}")

    # ── 方案 A: 混合效应模型（简化版：组均值去偏 + OLS） ──
    # 真正的混合效应模型需要 statsmodels 或 pymer4，
    # 此处用两步法近似：先计算每个孕妇的均值偏移，去偏后做 OLS
    print(f"\n{'─' * 50}")
    print("【方案 A: 组均值校正 + OLS (混合效应近似)】")
    print(f"{'─' * 50}")

    # 计算每个孕妇的均值
    from collections import defaultdict
    pid_indices = defaultdict(list)
    for i, pid in enumerate(pids):
        pid_indices[pid].append(i)

    # 去中心化 Y (减去个体均值 + 整体均值)
    Y_centered = Y.copy()
    for pid, idxs in pid_indices.items():
        if len(idxs) > 1:
            mu_p = Y[idxs].mean()
            Y_centered[idxs] = Y[idxs] - mu_p + Y.mean()

    # OLS: Y_centered ~ X_w + X_b + X_w²
    X1 = np.column_stack([np.ones(N), X_w, X_b, X_w**2])

    beta1 = np.linalg.lstsq(X1, Y_centered, rcond=None)[0]
    Y_pred1 = X1 @ beta1
    resid1 = Y_centered - Y_pred1
    RSS1 = np.sum(resid1**2)
    TSS1 = np.sum((Y_centered - Y_centered.mean())**2)
    R2_1 = 1 - RSS1 / TSS1

    # 系数显著性（t 统计量）
    n_params = X1.shape[1]
    df = N - n_params
    MSE1 = RSS1 / df
    var_beta1 = MSE1 * np.linalg.inv(X1.T @ X1).diagonal()
    se1 = np.sqrt(var_beta1)
    t1 = beta1 / se1
    # 近似 p 值，用正态近似
    from scipy.stats import norm
    p1 = 2 * (1 - norm.cdf(np.abs(t1)))

    print(f"  Y ~ 1 + 孕周 + BMI + 孕周²")
    print(f"  R² = {R2_1:.6f}, 调整R² = {1 - RSS1/TSS1 * (N-1)/(N-n_params-1):.6f}")
    print(f"  F = {(TSS1 - RSS1)/(n_params-1) / MSE1:.4f}")
    names = ["截距", "孕周", "BMI", "孕周²"]
    for i, (name, coef, se, t, p) in enumerate(zip(names, beta1, se1, t1, p1)):
        print(f"  {name}: beta={coef:.8f}, SE={se:.8f}, t={t:.4f}, p={p:.6e}")

    # ── 方案 B: 普通多元线性回归 ──
    print(f"\n{'─' * 50}")
    print("【方案 B: 普通线性回归 (无组校正)】")
    print(f"{'─' * 50}")

    X2 = np.column_stack([np.ones(N), X_w, X_b, X_w**2])
    beta2 = np.linalg.lstsq(X2, Y, rcond=None)[0]
    Y_pred2 = X2 @ beta2
    resid2 = Y - Y_pred2
    RSS2 = np.sum(resid2**2)
    TSS2 = np.sum((Y - Y.mean())**2)
    R2_2 = 1 - RSS2 / TSS2

    MSE2 = RSS2 / (N - n_params)
    var_beta2 = MSE2 * np.linalg.inv(X2.T @ X2).diagonal()
    se2 = np.sqrt(var_beta2)
    t2 = beta2 / se2
    p2 = 2 * (1 - norm.cdf(np.abs(t2)))

    print(f"  Y ~ 1 + 孕周 + BMI + 孕周²")
    print(f"  R² = {R2_2:.6f}, 调整R² = {1 - RSS2/TSS2 * (N-1)/(N-n_params-1):.6f}")
    print(f"  F = {(TSS2 - RSS2)/(n_params-1) / MSE2:.4f}")
    for i, (name, coef, se, t, p) in enumerate(zip(names, beta2, se2, t2, p2)):
        print(f"  {name}: beta={coef:.8f}, SE={se:.8f}, t={t:.4f}, p={p:.6e}")

    # ── 模型比较 ──
    print(f"\n{'─' * 50}")
    print("【方案对比】")
    print(f"{'─' * 50}")
    print(f"  方案A (组校正) R² = {R2_1:.4f}")
    print(f"  方案B (普通OLS) R² = {R2_2:.4f}")
    print(f"  AIC_A = {N*np.log(RSS1/N) + 2*n_params:.2f}")
    print(f"  AIC_B = {N*np.log(RSS2/N) + 2*n_params:.2f}")
    print(f"  差异(组校正效果): R²提升 = {(R2_1 - R2_2)*100:.2f}%")

    # ── 临床意义检查 ──
    print(f"\n{'─' * 50}")
    print("【临床意义检查】")
    print(f"{'─' * 50}")
    # 预测在一般 BMI (28) 下，从 12 周到 20 周的 Y 浓度增长
    bmi_test = 28.0
    for w_test in [10, 12, 14, 16, 18, 20, 22, 24]:
        x_test = np.array([1, w_test, bmi_test, w_test**2])
        y_pred_a = float(x_test @ beta1)
        y_pred_b = float(x_test @ beta2)
        above_a = ">=4%" if y_pred_a >= 0.04 else "<4%"
        above_b = ">=4%" if y_pred_b >= 0.04 else "<4%"
        print(f"  BMI={bmi_test}, 孕周={w_test}w: 方案A={y_pred_a:.6f} ({above_a}), "
              f"方案B={y_pred_b:.6f} ({above_b})")

    # ── 保存结果 ──
    results = {
        "round": 1,
        "model_a": {
            "name": "组均值校正+OLS (混合效应近似)",
            "n_samples": N,
            "n_individuals": len(pid_indices),
            "r_squared": float(R2_1),
            "adj_r_squared": float(1 - RSS1/TSS1 * (N-1)/(N-n_params-1)),
            "coefficients": {names[i]: float(beta1[i]) for i in range(n_params)},
            "p_values": {names[i]: float(p1[i]) for i in range(n_params)},
            "aic": float(N * np.log(RSS1/N) + 2*n_params),
        },
        "model_b": {
            "name": "普通线性回归",
            "n_samples": N,
            "r_squared": float(R2_2),
            "adj_r_squared": float(1 - RSS2/TSS2 * (N-1)/(N-n_params-1)),
            "coefficients": {names[i]: float(beta2[i]) for i in range(n_params)},
            "p_values": {names[i]: float(p2[i]) for i in range(n_params)},
            "aic": float(N * np.log(RSS2/N) + 2*n_params),
        },
        "clinical_implication": {
            f"bmi28_w{w}": {"model_a_pred": float(X_test @ beta1), "model_b_pred": float(X_test @ beta2)}
            for w, X_test in [(10, [1,10,28,100]), (12, [1,12,28,144]), (14, [1,14,28,196]),
                              (16, [1,16,28,256]), (18, [1,18,28,324]), (20, [1,20,28,400]),
                              (22, [1,22,28,484]), (24, [1,24,28,576])]
        },
    }
    out_path = OUT_DIR / "q1_baseline_comparison.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")

if __name__ == "__main__":
    main()
