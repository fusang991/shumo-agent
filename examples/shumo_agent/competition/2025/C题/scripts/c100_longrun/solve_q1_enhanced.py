"""
C题 Q1 增强模型 — 长周期实验 Round 2
方案A: 完整混合效应模型 (statsmodels MixedLM)
方案C: 分段线性混合效应模型

输出：
  - q1_enhanced_comparison.json: 模型比较结果
  - figures/q1_fit.png: 拟合图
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
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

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

def load_sheet(ws):
    rows = list(ws.iter_rows(values_only=True))
    if not rows: return {}, 0
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]
    data = {h:[] for h in headers}
    for row in rows[1:]:
        for i,h in enumerate(headers):
            data[h].append(row[i] if i<len(row) else None)
    return data, len(rows)-1

def main():
    print("="*60)
    print("C题 Q1 增强模型 — Round 2")
    print("="*60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    data, n = load_sheet(ws)
    print(f"加载 {n} 条男胎检测记录")

    # 找列
    def col(kws):
        for k in data:
            if any(kw in k for kw in kws): return k
        return None

    c_wk = col(["孕周"]); c_bmi = col(["BMI"]); c_yc = col(["Y染色体浓度"])
    c_pid = col(["孕妇代码"]); c_age = col(["年龄"]); c_ht = col(["身高"]); c_wt = col(["体重"])

    # 构建数据
    rows = []
    for i in range(n):
        pid = str(data[c_pid][i]) if data[c_pid][i] else None
        wk = parse_weeks(data[c_wk][i])
        bmi = data[c_bmi][i]; yc = data[c_yc][i]
        age = data[c_age][i]; ht = data[c_ht][i]; wt = data[c_wt][i]
        if pid and not np.isnan(wk) and bmi is not None and yc is not None \
           and not (isinstance(bmi,float) and np.isnan(bmi)) \
           and not (isinstance(yc,float) and np.isnan(yc)):
            rows.append({
                "pid": pid, "wk": wk, "bmi": float(bmi), "yc": float(yc),
                "age": float(age) if age and not np.isnan(float(age)) else np.nan,
                "ht": float(ht) if ht and not np.isnan(float(ht)) else np.nan,
                "wt": float(wt) if wt and not np.isnan(float(wt)) else np.nan,
            })

    N = len(rows)
    print(f"有效样本量: {N}, 唯一孕妇: {len(set(r['pid'] for r in rows))}")

    # ─── 方案 A: 完整混合效应模型 ───
    print(f"\n{'─'*50}")
    print("【方案 A: 完整混合效应模型 (statsmodels MixedLM)】")
    print(f"{'─'*50}")

    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    import pandas as pd

    df = pd.DataFrame(rows)
    df["wk2"] = df["wk"]**2
    df["age"] = df["age"].fillna(df["age"].median())
    df["bmi_c"] = df["bmi"] - df["bmi"].mean()
    df["wk_c"] = df["wk"] - df["wk"].mean()

    # 方案 A1: 随机截距模型
    try:
        md_a1 = smf.mixedlm("yc ~ wk_c + bmi_c + wk2", df, groups=df["pid"])
        mdf_a1 = md_a1.fit(reml=True)
        print("\n  A1 (随机截距):")
        print(mdf_a1.summary())
        converged_a1 = True
    except Exception as e:
        print(f"  A1 失败: {e}")
        converged_a1 = False
        mdf_a1 = None

    # 方案 A2: 随机截距 + 随机斜率 (孕周)
    try:
        md_a2 = smf.mixedlm("yc ~ wk_c + bmi_c + wk2", df, groups=df["pid"],
                            re_formula="~wk_c")
        mdf_a2 = md_a2.fit(reml=True)
        print("\n  A2 (随机截距+随机斜率):")
        print(mdf_a2.summary())
        converged_a2 = True
    except Exception as e:
        print(f"  A2 失败: {e}")
        converged_a2 = False
        mdf_a2 = None

    # ─── 方案 C: 分段线性混合模型 ───
    print(f"\n{'─'*50}")
    print("【方案 C: 分段线性混合效应模型】")
    print(f"{'─'*50}")
    # 断点: 12w, 16w, 20w
    knots = [12, 16, 20]
    for k in knots:
        df[f"wk_gt_{k}"] = np.maximum(df["wk"] - k, 0)

    formula_c = "yc ~ wk" + "".join(f" + wk_gt_{k}" for k in knots) + " + bmi_c"
    try:
        md_c = smf.mixedlm(formula_c, df, groups=df["pid"])
        mdf_c = md_c.fit(reml=True)
        print(f"\n  公式: {formula_c}")
        print(mdf_c.summary())
        converged_c = True
    except Exception as e:
        print(f"  方案C 失败: {e}")
        converged_c = False
        mdf_c = None

    # ─── 模型比较 ───
    print(f"\n{'─'*50}")
    print("【模型比较】")
    print(f"{'─'*50}")

    models_info = {}
    for name, mdf in [("A1_随机截距", mdf_a1), ("A2_随机斜率", mdf_a2), ("C_分段线性", mdf_c)]:
        if mdf is not None:
            ll = mdf.llf
            n_params = len(mdf.fe_params) + len(mdf.random_effects[list(mdf.random_effects.keys())[0]]) if mdf.random_effects else len(mdf.fe_params)
            # 实际参数数需要更精确计算
            aic = mdf.aic
            bic = mdf.bic
            models_info[name] = {
                "log_likelihood": float(ll),
                "aic": float(aic),
                "bic": float(bic),
                "n_fe_params": len(mdf.fe_params),
                "converged": True,
            }
            print(f"  {name}: AIC={aic:.2f}, BIC={bic:.2f}, LL={ll:.4f}")
        else:
            models_info[name] = {"converged": False}

    # 选择最优模型
    best_model = min(models_info.items(), key=lambda x: x[1].get("aic", float("inf")))
    print(f"\n  最优模型 (AIC): {best_model[0]}")

    # ─── 预测评估 (保留的模型) ───
    mdf_best = mdf_a2 if converged_a2 else (mdf_a1 if converged_a1 else mdf_c)
    best_name = "A2_随机斜率" if converged_a2 else ("A1_随机截距" if converged_a1 else "C_分段线性")

    # 计算 R² (条件R²: 固定+随机效应的解释)
    if mdf_best is not None:
        y_obs = df["yc"].values
        y_pred_fe = mdf_best.fittedvalues  # 固定效应预测
        resid = y_obs - y_pred_fe
        ss_res = np.sum(resid**2)
        ss_tot = np.sum((y_obs - y_obs.mean())**2)
        r2_conditional = 1 - ss_res/ss_tot
        print(f"\n  {best_name} 条件R² = {r2_conditional:.4f}")

    # ─── 可视化 ───
    print(f"\n{'─'*50}")
    print("【可视化】")
    print(f"{'─'*50}")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(2, 2, figsize=(14, 10))

        # 1. Y浓度 ~ 孕周 散点 + 拟合线
        ax = axes[0, 0]
        ax.scatter(df["wk"], df["yc"], alpha=0.3, s=5, c="steelblue")
        # 拟合线 (BMI=中位数)
        bmi_med = df["bmi"].median()
        wk_range = np.linspace(df["wk"].min(), df["wk"].max(), 100)
        if converged_a2:
            fe = mdf_a2.fe_params
            y_fit = (fe["Intercept"] + fe["wk_c"]*(wk_range - df["wk"].mean())
                     + fe["bmi_c"]*(bmi_med - df["bmi"].mean())
                     + fe["wk2"]*(wk_range**2))
        else:
            y_fit = np.zeros_like(wk_range)
        ax.plot(wk_range, y_fit, "r-", linewidth=2, label=f"最佳模型: {best_name}")
        ax.axhline(0.04, color="gray", linestyle="--", alpha=0.7, label="4% 阈值")
        ax.set_xlabel("孕周"); ax.set_ylabel("Y染色体浓度")
        ax.set_title("Y浓度 ~ 孕周"); ax.legend(); ax.grid(True, alpha=0.3)

        # 2. Y浓度 ~ BMI 散点
        ax = axes[0, 1]
        ax.scatter(df["bmi"], df["yc"], alpha=0.3, s=5, c="darkorange")
        ax.axhline(0.04, color="gray", linestyle="--", alpha=0.7, label="4% 阈值")
        ax.set_xlabel("BMI"); ax.set_ylabel("Y染色体浓度")
        ax.set_title("Y浓度 ~ BMI"); ax.legend(); ax.grid(True, alpha=0.3)

        # 3. 不同BMI分组的Y浓度-孕周曲线
        ax = axes[1, 0]
        bmi_groups = [(25, "BMI<28"), (30, "BMI 28-32"), (34, "BMI 32-36"), (38, "BMI≥36")]
        if converged_a2:
            fe = mdf_a2.fe_params
            for bmi_val, label in bmi_groups:
                y_fit = (fe["Intercept"] + fe["wk_c"]*(wk_range - df["wk"].mean())
                         + fe["bmi_c"]*(bmi_val - df["bmi"].mean())
                         + fe["wk2"]*(wk_range**2))
                ax.plot(wk_range, y_fit, linewidth=2, label=label)
        ax.axhline(0.04, color="gray", linestyle="--", alpha=0.7)
        ax.set_xlabel("孕周"); ax.set_ylabel("Y染色体浓度")
        ax.set_title("不同BMI分组拟合曲线"); ax.legend(); ax.grid(True, alpha=0.3)

        # 4. 残差图
        ax = axes[1, 1]
        if mdf_best is not None:
            ax.scatter(y_pred_fe, resid, alpha=0.3, s=5)
            ax.axhline(0, color="red", linestyle="--")
        ax.set_xlabel("拟合值"); ax.set_ylabel("残差")
        ax.set_title("残差图"); ax.grid(True, alpha=0.3)

        plt.tight_layout()
        fig_path = FIG_DIR / "q1_enhanced_fit.png"
        plt.savefig(fig_path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"  图已保存: {fig_path}")
    except Exception as e:
        print(f"  可视化失败: {e}")

    # ─── 结果保存 ───
    result = {
        "round": 2,
        "n_samples": N,
        "n_individuals": len(set(r["pid"] for r in rows)),
        "models": models_info,
        "best_model": best_name,
        "conditional_r2": float(r2_conditional) if mdf_best is not None else None,
        "coefficients_a2": {k: float(v) for k,v in mdf_a2.fe_params.items()} if converged_a2 else None,
        "coefficients_c": {k: float(v) for k,v in mdf_c.fe_params.items()} if converged_c else None,
    }
    out_path = OUT_DIR / "q1_enhanced_comparison.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")

if __name__ == "__main__":
    main()
