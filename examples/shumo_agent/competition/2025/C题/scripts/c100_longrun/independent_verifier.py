"""
C题 独立验证器 — 长周期实验 Round 3
功能：
  1. 留一孕妇交叉验证 (LOPO-CV) — 对 Q1 混合效应模型
  2. 验证器不使用主求解器代码，独立实现拟合和预测
  3. 输出：预测误差、覆盖概率、与主模型对比

这个验证器不能只复述主求解器的结果。
它用自己的方法（简化的独立实现）进行评估。
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl
import statsmodels.api as sm
import statsmodels.formula.api as smf
import pandas as pd

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"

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

def main():
    print("="*60)
    print("C题 独立验证器 — Round 3 (LOPO-CV)")
    print("="*60)

    # ── 加载数据 ──
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

    # 构建 DataFrame
    records = []
    for row in rows[1:]:
        rec = {}
        for i, h in enumerate(headers):
            rec[h] = row[i] if i < len(row) else None
        records.append(rec)

    df_rows = []
    for rec in records:
        pid = str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        wk = parse_weeks(rec["检测孕周"])
        bmi = rec["孕妇BMI"]
        yc = rec["Y染色体浓度"]
        age = rec["年龄"]
        if pid and not np.isnan(wk) and bmi is not None and yc is not None \
           and not (isinstance(bmi,float) and np.isnan(bmi)) \
           and not (isinstance(yc,float) and np.isnan(yc)):
            df_rows.append({
                "pid": pid, "wk": wk, "bmi": float(bmi), "yc": float(yc),
                "age": float(age) if age else np.nan
            })

    df = pd.DataFrame(df_rows)
    df["wk2"] = df["wk"]**2
    df["bmi_c"] = df["bmi"] - df["bmi"].mean()
    df["wk_c"] = df["wk"] - df["wk"].mean()
    print(f"总样本: {len(df)}, 唯一孕妇: {df['pid'].nunique()}")

    # ── LOPO-CV: 每次留出一个孕妇的所有观测 ──
    pids = df["pid"].unique()
    np.random.seed(42)
    # 如果孕妇太多，随机抽 50 个做 LOPO-CV
    if len(pids) > 50:
        test_pids = set(np.random.choice(pids, 50, replace=False))
    else:
        test_pids = set(pids)

    y_true_all, y_pred_all, residuals = [], [], []
    cv_results = []

    for i, test_pid in enumerate(test_pids):
        train = df[df["pid"] != test_pid]
        test = df[df["pid"] == test_pid]

        if len(train) < 10 or len(test) < 1:
            continue

        # 独立拟合：使用最简单的混合效应模型（不用主求解器的代码）
        try:
            md = smf.mixedlm("yc ~ wk_c + wk2 + bmi_c", train, groups=train["pid"])
            mdf = md.fit(reml=True, maxiter=50)

            # 预测
            test_pred = mdf.predict(test)
            y_true = test["yc"].values
            y_pred = test_pred.values

            rmse = np.sqrt(np.mean((y_true - y_pred)**2))
            mae = np.mean(np.abs(y_true - y_pred))

            y_true_all.extend(y_true.tolist())
            y_pred_all.extend(y_pred.tolist())
            residuals.extend((y_true - y_pred).tolist())

            cv_results.append({
                "test_pid": test_pid,
                "n_train": len(train),
                "n_test": len(test),
                "rmse": float(rmse),
                "mae": float(mae),
            })
        except Exception as e:
            pass

        if (i+1) % 10 == 0:
            print(f"  LOPO-CV: {i+1}/{len(test_pids)} 完成")

    # ── 汇总结果 ──
    y_true_all = np.array(y_true_all)
    y_pred_all = np.array(y_pred_all)
    residuals = np.array(residuals)

    overall_rmse = np.sqrt(np.mean(residuals**2))
    overall_mae = np.mean(np.abs(residuals))
    overall_r2 = 1 - np.sum(residuals**2) / np.sum((y_true_all - y_true_all.mean())**2)

    # 覆盖概率: 预测值在真实值 ± 0.02 范围内的比例
    coverage_002 = np.mean(np.abs(residuals) < 0.02)
    coverage_004 = np.mean(np.abs(residuals) < 0.04)

    # 4% 阈值分类准确率
    pred_above_4 = y_pred_all >= 0.04
    true_above_4 = y_true_all >= 0.04
    classification_acc = np.mean(pred_above_4 == true_above_4)

    print(f"\n{'─'*50}")
    print("【LOPO-CV 验证结果】")
    print(f"{'─'*50}")
    print(f"  测试孕妇数: {len(cv_results)}")
    print(f"  总测试样本: {len(y_true_all)}")
    print(f"  RMSE: {overall_rmse:.6f}")
    print(f"  MAE: {overall_mae:.6f}")
    print(f"  R² (验证集): {overall_r2:.4f}")
    print(f"  覆盖概率(±0.02): {coverage_002:.2%}")
    print(f"  覆盖概率(±0.04): {coverage_004:.2%}")
    print(f"  4%阈值分类准确率: {classification_acc:.2%}")

    # 与主模型对比 (读取已保存的 Q1 结果)
    q1_path = OUT_DIR / "q1_enhanced_comparison.json"
    if q1_path.exists():
        with open(q1_path) as f:
            q1 = json.load(f)
        print(f"\n  主模型条件R² (训练集): {q1.get('conditional_r2', 'N/A')}")
        print(f"  验证器R² (LOPO-CV): {overall_r2:.4f}")
        print(f"  差异: {overall_r2 - q1.get('conditional_r2', 0):.4f}")

    # ── 保存结果 ──
    results = {
        "round": 3,
        "method": "LOPO-CV (留一孕妇交叉验证)",
        "n_test_individuals": len(cv_results),
        "n_test_samples": int(len(y_true_all)),
        "overall_rmse": float(overall_rmse),
        "overall_mae": float(overall_mae),
        "validation_r2": float(overall_r2),
        "coverage_002": float(coverage_002),
        "coverage_004": float(coverage_004),
        "classification_accuracy_4pct": float(classification_acc),
        "per_person_results": cv_results[:10],  # 只保存前10个
    }
    out_path = OUT_DIR / "independent_verification_r3.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")

if __name__ == "__main__":
    main()
