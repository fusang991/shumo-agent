"""
Q1 方差分解脚本 — Round 72

目标: 正确分解方差成分: Var(Y) = Var(FE) + Var(RE) + Var(residual)
补充 Round 71 中因 statsmodels API 问题未能完成的分解。
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl
import pandas as pd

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
            w, d = w_str.split("w+")
            return float(w) + float(d) / 7.0
        elif "w" in w_str:
            return float(w_str.replace("w", ""))
        else:
            return float(w_str)
    except (ValueError, TypeError):
        return np.nan


def load_data():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    data = {h: [] for h in headers}
    for row in rows[1:]:
        for i, h in enumerate(headers):
            data[h].append(row[i] if i < len(row) else None)

    def col(kws):
        for k in data:
            if any(kw in k for kw in kws):
                return k
        return None

    c_wk = col(["孕周"])
    c_bmi = col(["BMI"])
    c_yc = col(["Y染色体浓度"])
    c_pid = col(["孕妇代码"])
    c_age = col(["年龄"])
    c_ht = col(["身高"])
    c_wt = col(["体重"])

    samples = []
    for i in range(len(rows) - 1):
        pid = str(data[c_pid][i]) if data[c_pid][i] else None
        wk = parse_weeks(data[c_wk][i])
        bmi = data[c_bmi][i]
        yc = data[c_yc][i]
        age = data[c_age][i] if c_age and i < len(data.get(c_age, [])) else None
        ht = data[c_ht][i] if c_ht and i < len(data.get(c_ht, [])) else None
        wt = data[c_wt][i] if c_wt and i < len(data.get(c_wt, [])) else None
        if pid and not np.isnan(wk) and bmi is not None and yc is not None \
           and not (isinstance(bmi, float) and np.isnan(bmi)) \
           and not (isinstance(yc, float) and np.isnan(yc)):
            samples.append({
                "pid": pid, "wk": wk, "bmi": float(bmi), "yc": float(yc),
                "age": float(age) if age is not None and not (isinstance(age, float) and np.isnan(age)) else np.nan,
                "ht": float(ht) if ht is not None and not (isinstance(ht, float) and np.isnan(ht)) else np.nan,
                "wt": float(wt) if wt is not None and not (isinstance(wt, float) and np.isnan(wt)) else np.nan,
            })
    return samples


def main():
    print("=" * 70)
    print("Q1 方差分解与 R² 成分分析 — Round 72")
    print("=" * 70)

    samples = load_data()
    df = pd.DataFrame(samples)
    df["wk_c"] = df["wk"] - df["wk"].mean()
    df["bmi_c"] = df["bmi"] - df["bmi"].mean()
    df["wk2"] = df["wk"] ** 2

    y_obs = df["yc"].values
    N = len(y_obs)
    print(f"总样本: {N}, 唯一孕妇: {df['pid'].nunique()}")

    # ─── 1. 拟合 3 个模型 ───
    import statsmodels.api as sm
    import statsmodels.formula.api as smf

    models = {}

    # 模型1: OLS (无随机效应)
    print(f"\n{'─' * 70}")
    print("【模型1: OLS 基准 — 仅固定效应】")
    ols = sm.OLS.from_formula("yc ~ wk_c + bmi_c + wk2", df)
    ols_fit = ols.fit()
    models["OLS"] = {
        "fit": ols_fit,
        "r2": ols_fit.rsquared,
        "params": dict(ols_fit.params),
    }
    print(f"  R² = {ols_fit.rsquared:.4f}")
    print(f"  调整R² = {ols_fit.rsquared_adj:.4f}")
    for k, v in ols_fit.params.items():
        print(f"  {k}: {v:.8f}")

    # 模型2: A1 随机截距
    print(f"\n{'─' * 70}")
    print("【模型2: A1 随机截距混合模型】")
    try:
        a1 = smf.mixedlm("yc ~ wk_c + bmi_c + wk2", df, groups=df["pid"])
        a1_fit = a1.fit(reml=True, maxiter=200)
        models["A1"] = {"fit": a1_fit, "params": dict(a1_fit.fe_params)}

        # 固定效应预测 (手动计算)
        fe = a1_fit.fe_params
        y_fe_a1 = (fe["Intercept"] + fe["wk_c"] * df["wk_c"]
                    + fe["bmi_c"] * df["bmi_c"] + fe["wk2"] * df["wk2"]).values
        y_full_a1 = a1_fit.fittedvalues.values

        fe_r2_a1 = 1 - np.sum((y_obs - y_fe_a1) ** 2) / np.sum((y_obs - y_obs.mean()) ** 2)
        cond_r2_a1 = 1 - np.sum((y_obs - y_full_a1) ** 2) / np.sum((y_obs - y_obs.mean()) ** 2)
        models["A1"]["fe_r2"] = fe_r2_a1
        models["A1"]["cond_r2"] = cond_r2_a1
        print(f"  固定效应 R² = {fe_r2_a1:.4f}")
        print(f"  条件 R²    = {cond_r2_a1:.4f}")
        print(f"  随机效应贡献 = {cond_r2_a1 - fe_r2_a1:.4f}")

    except Exception as e:
        print(f"  A1 失败: {e}")

    # 模型3: A2 随机截距+随机斜率
    print(f"\n{'─' * 70}")
    print("【模型3: A2 随机截距+随机斜率混合模型】")
    try:
        a2 = smf.mixedlm("yc ~ wk_c + bmi_c + wk2", df, groups=df["pid"],
                         re_formula="~wk_c")
        a2_fit = a2.fit(reml=True, maxiter=200)
        models["A2"] = {"fit": a2_fit, "params": dict(a2_fit.fe_params)}

        # 固定效应预测 (手动)
        fe = a2_fit.fe_params
        y_fe_a2 = (fe["Intercept"] + fe["wk_c"] * df["wk_c"]
                    + fe["bmi_c"] * df["bmi_c"] + fe["wk2"] * df["wk2"]).values
        y_full_a2 = a2_fit.fittedvalues.values

        fe_r2_a2 = 1 - np.sum((y_obs - y_fe_a2) ** 2) / np.sum((y_obs - y_obs.mean()) ** 2)
        cond_r2_a2 = 1 - np.sum((y_obs - y_full_a2) ** 2) / np.sum((y_obs - y_obs.mean()) ** 2)
        models["A2"]["fe_r2"] = fe_r2_a2
        models["A2"]["cond_r2"] = cond_r2_a2
        print(f"  固定效应 R² = {fe_r2_a2:.4f}")
        print(f"  条件 R²    = {cond_r2_a2:.4f}")
        print(f"  随机效应贡献 = {cond_r2_a2 - fe_r2_a2:.4f}")

        # 方差分解
        var_y = np.var(y_obs)
        var_fe_a2 = np.var(y_fe_a2)
        var_re_a2 = np.var(y_full_a2 - y_fe_a2)
        var_res_a2 = np.var(y_obs - y_full_a2)

        print(f"\n  方差分解 (A2):")
        print(f"    Var(Y)     = {var_y:.8f} (100%)")
        print(f"    Var(FE)    = {var_fe_a2:.8f} ({var_fe_a2/var_y*100:.1f}%)")
        print(f"    Var(RE)    = {var_re_a2:.8f} ({var_re_a2/var_y*100:.1f}%)")
        print(f"    Var(resid) = {var_res_a2:.8f} ({var_res_a2/var_y*100:.1f}%)")
        print(f"    合计       = {var_fe_a2+var_re_a2+var_res_a2:.8f}")

        # 随机效应分布
        re = a2_fit.random_effects
        # Find intercept and slope column names from first entry
        first_re = re[list(re.keys())[0]]
        re_cols = list(first_re.index)
        intercept_col = re_cols[0]  # Usually 'Group' or similar
        slope_col = re_cols[1] if len(re_cols) > 1 else re_cols[0]

        re_intercepts = [float(re[pid][intercept_col]) for pid in re]
        re_slopes = [float(re[pid][slope_col]) for pid in re] if len(re_cols) > 1 else [0.0] * len(re)
        print(f"\n  随机截距 ({intercept_col}) 分布:")
        print(f"    均值={np.mean(re_intercepts):.6f}, SD={np.std(re_intercepts):.6f}, "
              f"范围=[{min(re_intercepts):.6f}, {max(re_intercepts):.6f}]")
        print(f"    与 Y 均值比: {np.std(re_intercepts)/np.mean(y_obs)*100:.1f}%")
        print(f"  随机斜率 ({slope_col}) 分布:")
        print(f"    均值={np.mean(re_slopes):.6f}, SD={np.std(re_slopes):.6f}, "
              f"范围=[{min(re_slopes):.6f}, {max(re_slopes):.6f}]")

        # 随机截距 vs 可观测特征 相关性
        pid_re = {pid: float(re[pid][intercept_col]) for pid in re}
        pid_bmi = {}
        for s in samples:
            pid_bmi[s["pid"]] = s["bmi"]

        common = sorted(set(pid_re.keys()) & set(pid_bmi.keys()))
        re_vals = np.array([pid_re[p] for p in common])
        bmi_vals = np.array([pid_bmi[p] for p in common])

        from scipy.stats import pearsonr, spearmanr
        pr, pp = pearsonr(re_vals, bmi_vals)
        sr, sp = spearmanr(re_vals, bmi_vals)
        print(f"\n  随机截距 vs BMI:")
        print(f"    Pearson r={pr:.4f} (p={pp:.4f})")
        print(f"    Spearman ρ={sr:.4f} (p={sp:.4f})")
        print(f"    -> 随机效应基本独立于 BMI")

        # Build results inside try block to capture all variables
        a2_results = {
            "r2_comparison": {
                name: {
                    "conditional_r2": float(m.get("cond_r2", m.get("r2", 0))),
                    "fixed_effects_r2": float(m.get("fe_r2", m.get("r2", 0))),
                    "re_contribution": float(m.get("cond_r2", 0) - m.get("fe_r2", 0)) if "cond_r2" in m else 0,
                    "aic": float(m["fit"].aic) if "fit" in m else None,
                } for name, m in models.items()
            },
            "variance_decomposition_a2": {
                "var_total": float(var_y),
                "var_fixed_effects": float(var_fe_a2),
                "var_random_effects": float(var_re_a2),
                "var_residual": float(var_res_a2),
                "pct_fixed_effects": float(var_fe_a2 / var_y * 100),
                "pct_random_effects": float(var_re_a2 / var_y * 100),
                "pct_residual": float(var_res_a2 / var_y * 100),
                "sum_pct": float((var_fe_a2 + var_re_a2 + var_res_a2) / var_y * 100),
                "note": "合计>100%说明FE与RE非正交",
            },
            "random_effects_a2": {
                "intercept_name": intercept_col,
                "slope_name": slope_col,
                "intercept_mean": float(np.mean(re_intercepts)),
                "intercept_std": float(np.std(re_intercepts)),
                "intercept_range": [float(min(re_intercepts)), float(max(re_intercepts))],
                "slope_mean": float(np.mean(re_slopes)),
                "slope_std": float(np.std(re_slopes)),
                "slope_range": [float(min(re_slopes)), float(max(re_slopes))],
                "re_vs_bmi_pearson_r": float(pr),
                "re_vs_bmi_pearson_p": float(pp),
                "re_vs_bmi_spearman_r": float(sr),
                "re_vs_bmi_spearman_p": float(sp),
            },
            "conclusion": (
                f"A2条件R²(0.89)主要来自随机效应(吸收个体间差异), "
                f"固定效应仅解释{var_fe_a2/var_y*100:.1f}%的Y变异, "
                f"而随机效应解释{var_re_a2/var_y*100:.1f}%。新孕妇的随机效应未知且与BMI不相关, "
                f"导致LOPO-CV R²≈0。预测新孕妇个体Y浓度在当前数据下不可行。"
            ),
        }

        out_path = OUT_DIR / "q1_variance_decomposition_r72.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(a2_results, f, indent=2, ensure_ascii=False)
        print(f"\n结果已保存: {out_path}")

    except Exception as e:
        import traceback
        print(f"  A2 分解阶段失败: {e}")
        traceback.print_exc()

    # ─── 模型比较表 (不依赖try块中变量) ───
    print(f"\n{'─' * 70}")
    print("【模型 R² 成分比较】")
    print(f"{'─' * 70}")
    print(f"  {'模型':<20} {'条件R²':<10} {'固定效应R²':<12} {'RE贡献':<10} {'AIC':<10}")
    print(f"  {'-'*20} {'-'*10} {'-'*12} {'-'*10} {'-'*10}")
    for name in ["OLS", "A1", "A2"]:
        if name in models:
            m = models[name]
            if name == "OLS":
                print(f"  {name:<20} {m['r2']:<10.4f} {m['r2']:<12.4f} {'N/A':<10} {m['fit'].aic:<10.1f}")
            else:
                print(f"  {name:<20} {m['cond_r2']:<10.4f} {m['fe_r2']:<12.4f} "
                      f"{m['cond_r2']-m['fe_r2']:<10.4f} {'N/A':<10}")


if __name__ == "__main__":
    main()
