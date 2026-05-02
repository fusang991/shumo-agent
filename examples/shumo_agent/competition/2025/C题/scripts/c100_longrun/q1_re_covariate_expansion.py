"""
Q1 随机效应协变量扩展 — Round 83

在 A2 混合效应模型基础上，加入 IVF 状态、怀孕次数、生产次数作为固定效应，
检查能否解释部分随机效应方差。

输出:
  - q1_re_covariate_expansion_r83.json: 模型比较结果
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl
from statsmodels.regression.mixed_linear_model import MixedLM

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)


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
    except Exception:
        return np.nan


def load_and_prepare():
    """加载男胎数据并构建回归数据框"""
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    h2i = {h: i for i, h in enumerate(headers)}

    # 列映射
    col_map = {
        "pid": "孕妇代码",
        "week": "检测孕周",
        "bmi": "孕妇BMI",
        "y_conc": "Y染色体浓度",
        "ivf": "IVF妊娠",
        "preg_count": "怀孕次数",
        "birth_count": "生产次数",
    }

    records = []
    for row in rows[1:]:
        rec = {}
        for key, col_name in col_map.items():
            idx = h2i.get(col_name)
            rec[key] = row[idx] if idx is not None and idx < len(row) else None

        week = parse_weeks(rec["week"])
        y = float(rec["y_conc"]) if rec["y_conc"] is not None else np.nan
        bmi = float(rec["bmi"]) if rec["bmi"] is not None else np.nan
        pid = str(rec["pid"]).strip() if rec["pid"] else None

        # IVF: 自然受孕=0, 辅助生殖=1
        ivf_str = str(rec["ivf"]).strip() if rec["ivf"] else ""
        ivf = 0 if ivf_str == "自然受孕" else 1

        # 怀孕次数: "1"→1, "2"→2, "≥3"→3
        preg_str = str(rec["preg_count"]).strip() if rec["preg_count"] else "0"
        if preg_str == "≥3":
            preg = 3
        else:
            try:
                preg = float(preg_str)
            except:
                preg = np.nan

        # 生产次数
        birth = float(rec["birth_count"]) if rec["birth_count"] is not None else np.nan

        if pid is None or np.isnan(week) or np.isnan(y) or np.isnan(bmi):
            continue

        records.append({
            "pid": pid, "week": week, "bmi": bmi, "y": y,
            "ivf": ivf, "preg": preg, "birth": birth,
        })

    return records


def fit_mixed_model(df, extra_fe_names=None):
    """拟合混合效应模型 (随机截距+随机斜率)"""
    # 基础固定效应: week, week², bmi
    df["week2"] = df["week"] ** 2

    fe_cols = ["week", "week2", "bmi"]
    if extra_fe_names:
        for col in extra_fe_names:
            if col in df.columns:
                fe_cols.append(col)

    groups = df["pid"].values
    exog_fe = df[fe_cols].values
    endog = df["y"].values

    # 随机效应: 随机截距 + 随机斜率 (week)
    exog_re = np.column_stack([np.ones(len(df)), df["week"].values])

    try:
        model = MixedLM(endog, exog_fe, groups, exog_re=exog_re)
        result = model.fit(reml=True, maxiter=200)
        return result, fe_cols
    except Exception as e:
        print(f"    ⚠ MixedLM failed: {e}")
        return None, fe_cols


def compute_variance_decomposition(result):
    """计算方差分解"""
    # 提取方差成分
    vc = result.cov_re
    if hasattr(vc, 'iloc'):
        re_var_intercept = float(vc.iloc[0, 0])
        re_var_slope = float(vc.iloc[1, 1]) if vc.shape[0] > 1 else 0
    else:
        re_var_intercept = float(vc[0, 0]) if vc.ndim > 1 else float(vc[0])
        re_var_slope = float(vc[1, 1]) if vc.ndim > 1 and vc.shape[0] > 1 else 0

    resid_var = result.scale
    if hasattr(resid_var, 'iloc'):
        resid_var = float(resid_var.iloc[0])
    else:
        resid_var = float(resid_var)

    total_var = float(np.var(result.fittedvalues))

    # 条件 R² = 1 - resid / (resid + RE_intercept + RE_slope)
    total_re = re_var_intercept + re_var_slope
    cond_r2 = 1 - resid_var / (resid_var + total_re) if (resid_var + total_re) > 0 else 0

    # LL 和 AIC/BIC
    ll = float(result.llf)
    n_params = len(result.fe_params) + 3  # FE + RE cov + residual
    n_obs = len(result.fittedvalues)
    aic = -2 * ll + 2 * n_params
    bic = -2 * ll + n_params * np.log(n_obs)

    return {
        "re_intercept_variance": re_var_intercept,
        "re_slope_variance": re_var_slope,
        "residual_variance": resid_var,
        "total_variance": total_var,
        "conditional_r2": cond_r2,
        "log_likelihood": ll,
        "aic": aic,
        "bic": bic,
        "n_params": n_params,
    }


def main():
    print("=" * 70)
    print("Q1 随机效应协变量扩展 — Round 83")
    print("=" * 70)

    records = load_and_prepare()

    # 转为宽格式: 每孕妇第一行
    from collections import OrderedDict
    first_records = list(OrderedDict((r["pid"], r) for r in records).values())
    print(f"总记录: {len(records)}, 唯一孕妇: {len(first_records)}")

    # 检查协变量分布
    ivf_counts = defaultdict(int)
    preg_vals = defaultdict(int)
    for r in first_records:
        ivf_counts["IVF" if r["ivf"] == 1 else "自然受孕"] += 1
        preg_vals[f"preg={r['preg']:.0f}"] += 1
    print(f"IVF 分布: {dict(ivf_counts)}")
    print(f"怀孕次数分布: {dict(preg_vals)}")

    # 使用全部数据
    import pandas as pd
    df = pd.DataFrame(records)
    df = df.dropna(subset=["y", "week", "bmi", "ivf", "preg", "birth"])
    print(f"\n有效样本: {len(df)}, 孕妇: {df['pid'].nunique()}")

    # 模型配置
    configs = [
        ("base", "A2 基础模型 (周+周²+BMI)", []),
        ("+ivf", "A2 + IVF", ["ivf"]),
        ("+preg", "A2 + 怀孕次数", ["preg"]),
        ("+birth", "A2 + 生产次数", ["birth"]),
        ("+ivf+preg", "A2 + IVF + 怀孕次数", ["ivf", "preg"]),
        ("+all", "A2 + IVF + 怀孕次数 + 生产次数", ["ivf", "preg", "birth"]),
    ]

    all_results = {}
    best_model = None
    best_ll = -np.inf

    for key, desc, extra_fe in configs:
        print(f"\n{'=' * 50}")
        print(f"模型: {desc}")
        print('=' * 50)

        result, fe_cols = fit_mixed_model(df, extra_fe)
        if result is None:
            continue

        vd = compute_variance_decomposition(result)
        # fe_params/pvalues may be ndarray or Series depending on statsmodels version
        if hasattr(result.fe_params, 'index'):
            fe_keys = list(result.fe_params.index)
            fe_vals = {str(k): float(v) for k, v in result.fe_params.items()}
            fe_pvals = {str(k): float(v) for k, v in result.pvalues.items()}
        else:
            fe_keys = fe_cols
            fe_vals = {str(fe_cols[i]): float(result.fe_params[i]) for i in range(len(fe_cols))}
            fe_pvals = {str(fe_cols[i]): float(result.pvalues[i]) for i in range(len(fe_cols))}

        all_results[key] = {
            "description": desc,
            "fixed_effects": fe_keys,
            "fe_params": fe_vals,
            "fe_pvalues": fe_pvals,
            "variance_decomposition": vd,
            "n_women": df["pid"].nunique(),
            "n_obs": len(df),
        }

        # 打印
        print(f"  LL={vd['log_likelihood']:.1f}, AIC={vd['aic']:.1f}, cond R²={vd['conditional_r2']:.4f}")
        for k in fe_keys:
            v = fe_vals[k]
            p = fe_pvals[k]
            sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
            print(f"    {k}: {v:.4f} (p={p:.4f}){sig}")

        if vd['log_likelihood'] > best_ll:
            best_ll = vd['log_likelihood']
            best_model = key

    # 比较表
    print("\n" + "=" * 70)
    print("模型比较")
    print("=" * 70)
    print(f"{'模型':<20} {'LL':<12} {'AIC':<12} {'cond R²':<12} {'FE params':<12}")
    print("-" * 68)
    for key, desc, _ in configs:
        if key in all_results:
            r = all_results[key]
            n_fe = len(r["fe_params"])
            print(f"{key:<20} {r['variance_decomposition']['log_likelihood']:<12.1f} "
                  f"{r['variance_decomposition']['aic']:<12.1f} "
                  f"{r['variance_decomposition']['conditional_r2']:<12.4f} {n_fe:<12}")

    # 检验协变量显著性
    print(f"\n协变量显著性检验:")
    if best_model and best_model in all_results:
        br = all_results[best_model]
        for k, p in br["fe_pvalues"].items():
            if k in ["ivf", "preg", "birth"]:
                sig = "显著" if p < 0.05 else "不显著"
                print(f"  {k}: p={float(p):.4f} ({sig})")

    # 判断RE是否可解释
    base_vd = all_results.get("base", {}).get("variance_decomposition", {})
    full_vd = all_results.get("+all", {}).get("variance_decomposition", {})

    if base_vd and full_vd:
        re_reduction = base_vd.get("re_intercept_variance", 0) - full_vd.get("re_intercept_variance", 0)
        base_re = base_vd.get("re_intercept_variance", 0)
        if base_re > 0:
            re_explained_pct = 100 * re_reduction / base_re
        else:
            re_explained_pct = 0
        print(f"\n随机效应方差变化:")
        print(f"  基础模型 RE 方差: {base_re:.6f}")
        print(f"  全模型 RE 方差: {full_vd.get('re_intercept_variance', 0):.6f}")
        print(f"  RE 可解释比例: {re_explained_pct:.1f}%")
    else:
        re_explained_pct = None
        print(f"\n⚠ 模型比较不可用")

    # 结论
    conclusion = {
        "best_model": best_model,
        "base_ll": base_vd.get("log_likelihood"),
        "full_ll": full_vd.get("log_likelihood"),
        "base_cond_r2": base_vd.get("conditional_r2"),
        "full_cond_r2": base_vd.get("conditional_r2"),
        "re_explained_pct": re_explained_pct,
        "covariates_significant": {
            k: float(v) for k, v in all_results.get("+all", {}).get("fe_pvalues", {}).items()
            if k in ["ivf", "preg", "birth"]
        },
        "interpretation": None,
    }

    if re_explained_pct is not None and re_explained_pct < 5:
        conclusion["interpretation"] = "额外协变量对RE方差的解释极小，个体随机效应主要由不可观测因素决定"
    elif re_explained_pct is not None and re_explained_pct < 20:
        conclusion["interpretation"] = "协变量可解释部分RE方差，但大部分仍不可解释"
    else:
        conclusion["interpretation"] = "协变量可解释显著部分的RE方差"

    # 检查各协变量是否在任一模型中显著
    any_sig = False
    for key in all_results:
        for k, p in all_results[key]["fe_pvalues"].items():
            if k in ["ivf", "preg", "birth"] and float(p) < 0.05:
                any_sig = True
    conclusion["any_covariate_significant"] = any_sig

    output = {
        "round": 83,
        "n_women": df["pid"].nunique(),
        "n_obs": len(df),
        "models": all_results,
        "conclusion": conclusion,
    }

    out_path = OUT_DIR / "q1_re_covariate_expansion_r83.json"
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n结果保存: {out_path}")


if __name__ == "__main__":
    main()
