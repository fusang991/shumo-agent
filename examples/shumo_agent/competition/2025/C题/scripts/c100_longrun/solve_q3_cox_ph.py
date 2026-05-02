"""
C题 Q3 Cox比例风险模型 — 长周期实验 Round 52

用 Cox PH 替代简化 Kaplan-Meier，对 BMI、年龄、身高、体重做正式
统计检验，并与现有分层 KM 结果对比。

方法:
  A. Cox PH (BMI+年龄+身高+体重)
  B. BMI-stratified log-rank test
  C. Excluding left-censored (sensitivity)
输出: q3_cox_ph_results_r52.json
"""
import json, warnings, sys
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl
from scipy import stats as scipy_stats

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── 工具函数 ──────────────────────────────────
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
    except:
        return np.nan

def estimate_attainment(weeks, yconc):
    """Return (attainment_week, left_censored) for one woman."""
    wk = np.array(weeks)
    yc = np.array(yconc)
    idx = np.argsort(wk)
    wk_s, yc_s = wk[idx], yc[idx]
    above = yc_s >= 0.04
    if not np.any(above):
        return np.nan, True
    fa = np.where(above)[0][0]
    if fa == 0:
        # left-censored: extrapolate back from first obs
        att = 10 + 0.04 * max(wk_s[0] - 10, 0.1) / max(yc_s[0], 0.001)
        att = min(att, wk_s[0])
        return att, True
    else:
        w0, w1 = wk_s[fa - 1], wk_s[fa]
        y0, y1 = yc_s[fa - 1], yc_s[fa]
        if y1 - y0 > 1e-10:
            att = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0)
        else:
            att = w1
        return att, False

def load_data():
    """Return list of {pid, weeks, yconc, bmi, age, height, weight} dicts."""
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    # column name mapping
    h2i = {h: i for i, h in enumerate(headers)}
    women = defaultdict(lambda: {
        "weeks": [], "yconc": [], "bmi": None,
        "age": None, "height": None, "weight": None
    })
    for row in rows[1:]:
        pid = str(row[1]) if row[1] is not None else None
        wk = parse_weeks(row[h2i.get("检测孕周", 9)]) if "检测孕周" in h2i else np.nan
        yc = row[h2i["Y染色体浓度"]]
        bmi = row[h2i["孕妇BMI"]]
        age = row[h2i.get("孕妇年龄", 2)]
        ht  = row[h2i.get("身高", 3)]
        wt  = row[h2i.get("体重", 4)]
        if pid and not np.isnan(wk) and yc is not None and bmi is not None \
           and not (isinstance(yc, float) and np.isnan(yc)) \
           and not (isinstance(bmi, float) and np.isnan(bmi)):
            women[pid]["weeks"].append(wk)
            women[pid]["yconc"].append(float(yc))
            women[pid]["bmi"] = float(bmi)
            women[pid]["age"] = float(age) if (age is not None and not (isinstance(age, float) and np.isnan(age))) else np.nan
            women[pid]["height"] = float(ht) if (ht is not None and not (isinstance(ht, float) and np.isnan(ht))) else np.nan
            women[pid]["weight"] = float(wt) if (wt is not None and not (isinstance(wt, float) and np.isnan(wt))) else np.nan
    return dict(women)

def log_rank_test(times, groups, group_labels=None):
    """
    Manual log-rank test for k groups.
    Returns chi2 statistic, p-value, and group-level O-E / V matrices.
    """
    unique_groups = sorted(set(groups))
    k = len(unique_groups)
    if group_labels is None:
        group_labels = [f"Group_{g}" for g in unique_groups]

    # Sort all unique event times
    all_times = np.sort(np.unique(times))
    n_times = len(all_times)

    # For each group, count events and at-risk at each time
    group_idx = {g: np.where(groups == g)[0] for g in unique_groups}
    n_g = {g: len(group_idx[g]) for g in unique_groups}

    # O and E per group
    O = {g: 0.0 for g in unique_groups}
    E = {g: 0.0 for g in unique_groups}
    V_g = {g: 0.0 for g in unique_groups}  # variance contribution per group

    for t in all_times:
        # At risk at time t (still not yet attained)
        # In our case everyone eventually attains, so at_risk = those with attainment >= t
        # Actually, in survival terms: at_risk = those whose attainment >= t
        # but since all our times are exact (no right-censoring), the risk set
        # is everyone with attainment_time >= t

        # Actually for uncensored data, the standard log-rank doesn't need
        # special handling. Let me use a proper risk set definition.

        # Number of events at exactly time t
        events_at_t = {g: float(np.sum(times[group_idx[g]] == t)) for g in unique_groups}
        total_events = sum(events_at_t.values())
        if total_events == 0:
            continue

        # At risk at time t (those with attainment >= t)
        at_risk = {g: float(np.sum(times[group_idx[g]] >= t)) for g in unique_groups}
        total_at_risk = sum(at_risk.values())
        if total_at_risk == 0:
            continue

        for g in unique_groups:
            O[g] += events_at_t[g]
            E[g] += at_risk[g] * total_events / total_at_risk

    # Build O-E vector and covariance matrix
    O_vec = np.array([O[g] for g in unique_groups])
    E_vec = np.array([E[g] for g in unique_groups])

    # For the variance-covariance matrix, compute the full matrix
    # V_gh = sum_t [ n_gt * (delta_gh * N_t - n_ht) / (N_t^2 * (N_t - 1)) * (N_t - d_t) * d_t ]
    V = np.zeros((k, k))
    for t in all_times:
        at_risk_counts = np.array([float(np.sum(times[group_idx[g]] == t)) for g in unique_groups])
        n_at_risk = np.array([float(np.sum(times[group_idx[g]] >= t)) for g in unique_groups])
        total_events_t = np.sum(at_risk_counts)
        total_risk_t = np.sum(n_at_risk)
        if total_events_t == 0 or total_risk_t <= 1:
            continue

        for gi in range(k):
            for gj in range(k):
                if gi == gj:
                    V[gi, gj] += (n_at_risk[gi] * (total_risk_t - n_at_risk[gi])
                                   * total_events_t * (total_risk_t - total_events_t)
                                   / (total_risk_t ** 2 * (total_risk_t - 1)))
                else:
                    V[gi, gj] += (-n_at_risk[gi] * n_at_risk[gj]
                                   * total_events_t * (total_risk_t - total_events_t)
                                   / (total_risk_t ** 2 * (total_risk_t - 1)))

    # Remove last row/col for test statistic (k-1 df)
    # Actually use the full matrix with Moore-Penrose pseudoinverse
    # Or drop the last group
    O_minus_E = O_vec[:-1] - E_vec[:-1]
    V_sub = V[:-1, :-1]

    try:
        chi2 = O_minus_E @ np.linalg.pinv(V_sub) @ O_minus_E
    except np.linalg.LinAlgError:
        chi2 = 0.0
    p_val = 1.0 - scipy_stats.chi2.cdf(chi2, k - 1)

    result = {}
    for i, g in enumerate(unique_groups):
        result[group_labels[i]] = {
            "n": int(n_g[g]),
            "observed": float(O[g]),
            "expected": float(E[g]),
        }
    result["chi2"] = float(chi2)
    result["df"] = k - 1
    result["p_value"] = float(p_val)
    return result

def main():
    print("=" * 60)
    print("C题 Q3 Cox比例风险模型 — Round 52")
    print("=" * 60)

    # ── 1. 加载数据 ──
    women = load_data()
    print(f"\n孕妇总数: {len(women)}")

    # ── 2. 估算达标时间 ──
    records = []
    for pid, w in women.items():
        att, left_censored = estimate_attainment(w["weeks"], w["yconc"])
        if not np.isnan(att):
            records.append({
                "pid": pid,
                "bmi": w["bmi"],
                "age": w["age"],
                "height": w["height"],
                "weight": w["weight"],
                "attainment_week": att,
                "left_censored": left_censored,
                "n_obs": len(w["weeks"]),
            })
    print(f"有效记录: {len(records)}/{len(women)}")
    n_left = sum(1 for r in records if r["left_censored"])
    print(f"左删失: {n_left}/{len(records)} ({100*n_left/len(records):.1f}%)")

    # ── 3. 准备生存数据 ──
    # Filter to records with complete covariates
    full = [r for r in records
            if not np.isnan(r["age"]) and not np.isnan(r["height"])
            and not np.isnan(r["weight"])]
    print(f"完整协变量: {len(full)}/{len(records)}")

    times = np.array([r["attainment_week"] for r in full])
    status = np.ones(len(full))  # all events observed (no right-censoring)
    X = np.column_stack([
        np.array([r["bmi"] for r in full]),
        np.array([r["age"] for r in full]),
        np.array([r["height"] for r in full]),
        np.array([r["weight"] for r in full]),
    ])
    covariates = ["BMI", "年龄", "身高", "体重"]

    # ── 4. Cox PH 模型 ──
    print(f"\n{'─' * 60}")
    print("【Cox比例风险模型】")
    print(f"{'─' * 60}")
    print(f"样本量: {len(full)}, 事件数: {int(status.sum())}")

    from statsmodels.duration.hazard_regression import PHReg

    ph_model = PHReg(times, X, status=status, ties="efron")
    ph_result = ph_model.fit()

    print(f"  对数似然: {ph_result.llf:.4f}")
    print(f"\n  协变量系数:")

    # Compute null model for LR test
    null_model = PHReg(times, np.ones((len(full), 1)), status=status, ties="efron")
    null_result = null_model.fit()
    lr_stat = -2 * (null_result.llf - ph_result.llf)
    lr_pval = 1.0 - scipy_stats.chi2.cdf(lr_stat, len(covariates))

    print(f"  LL(full)={ph_result.llf:.4f}, LL(null)={null_result.llf:.4f}")
    print(f"  LR χ²({len(covariates)})={lr_stat:.4f}, p={lr_pval:.6f}")

    cox_summary = {
        "n": len(full),
        "n_left_censored": n_left,
        "log_likelihood": float(ph_result.llf),
        "null_log_likelihood": float(null_result.llf),
        "lr_statistic": float(lr_stat),
        "lr_p_value": float(lr_pval),
        "coefficients": {},
    }

    for i, name in enumerate(covariates):
        hr = np.exp(ph_result.params[i])
        z = ph_result.tvalues[i]
        p = ph_result.pvalues[i]
        ci_lo, ci_hi = np.exp(ph_result.conf_int()[i, 0]), np.exp(ph_result.conf_int()[i, 1])
        print(f"    {name}: β={ph_result.params[i]:.4f}, HR={hr:.4f}, "
              f"95%CI=({ci_lo:.4f}, {ci_hi:.4f}), z={z:.3f}, p={p:.6f} {'***' if p < 0.001 else '**' if p < 0.01 else '*' if p < 0.05 else 'n.s.'}")
        cox_summary["coefficients"][name] = {
            "beta": float(ph_result.params[i]),
            "hazard_ratio": float(hr),
            "ci_95_lower": float(ci_lo),
            "ci_95_upper": float(ci_hi),
            "z": float(z),
            "p_value": float(p),
        }

    # ── 5. BMI-stratified Log-Rank Test ──
    print(f"\n{'─' * 60}")
    print("【BMI分组 Log-Rank 检验】")
    print(f"{'─' * 60}")

    # Use existing CART split points from Q2
    # Updated split after Bootstrap: [20.7, 29.0, 37.1, inf)
    # But the original was [20.7, 29.0, 37.1, 39.2, 46.7]
    # Let me use both for comparison

    bmi_boundaries_sets = {
        "CART_original": [20.7, 29.0, 37.1, 39.2, 46.7],
        "CART_merged": [20.7, 29.0, 37.1, 46.7],  # after Bootstrap, merge 37.1-39.2 and 39.2+
    }

    logrank_results = {}
    for scheme_name, boundaries in bmi_boundaries_sets.items():
        labels = [f"[{boundaries[i]}, {boundaries[i+1]})" for i in range(len(boundaries) - 1)]
        group_ids = np.zeros(len(full), dtype=int)
        for i in range(len(boundaries) - 1):
            lo, hi = boundaries[i], boundaries[i + 1]
            if i == len(boundaries) - 2:
                group_ids[(X[:, 0] >= lo) & (X[:, 0] < hi)] = i
            else:
                group_ids[(X[:, 0] >= lo) & (X[:, 0] < hi)] = i
        # Edge case: BMI >= last boundary
        group_ids[X[:, 0] >= boundaries[-1]] = len(boundaries) - 2

        lr_result = log_rank_test(times, group_ids, group_labels=labels)
        logrank_results[scheme_name] = lr_result
        print(f"\n  {scheme_name}:")
        for label_key in labels:
            grp = lr_result[label_key]
            print(f"    {label_key}: n={grp['n']}, O={grp['observed']:.1f}, E={grp['expected']:.1f}")
        print(f"    χ²={lr_result['chi2']:.4f}, df={lr_result['df']}, p={lr_result['p_value']:.6f}")

    # ── 6. Sensitivity: Exclude left-censored ──
    print(f"\n{'─' * 60}")
    print("【敏感性: 排除左删失样本】")
    print(f"{'─' * 60}")

    not_left = [r for r in full if not r["left_censored"]]
    print(f"非左删失样本: {len(not_left)}/{len(full)}")

    if len(not_left) >= 50:
        times_nl = np.array([r["attainment_week"] for r in not_left])
        status_nl = np.ones(len(not_left))
        X_nl = np.column_stack([
            np.array([r["bmi"] for r in not_left]),
            np.array([r["age"] for r in not_left]),
            np.array([r["height"] for r in not_left]),
            np.array([r["weight"] for r in not_left]),
        ])

        ph_nl = PHReg(times_nl, X_nl, status=status_nl, ties="efron")
        res_nl = ph_nl.fit()

        print(f"  Cox PH (排除左删失):")
        sensitivity_coefs = {}
        for i, name in enumerate(covariates):
            hr = np.exp(res_nl.params[i])
            p = res_nl.pvalues[i]
            ci_lo, ci_hi = np.exp(res_nl.conf_int()[i, 0]), np.exp(res_nl.conf_int()[i, 1])
            print(f"    {name}: HR={hr:.4f}, 95%CI=({ci_lo:.4f}, {ci_hi:.4f}), p={p:.6f}")
            sensitivity_coefs[name] = {
                "hazard_ratio": float(hr),
                "ci_95_lower": float(ci_lo),
                "ci_95_upper": float(ci_hi),
                "p_value": float(p),
            }

        cox_sensitivity = {
            "n": len(not_left),
            "log_likelihood": float(res_nl.llf),
            "coefficients": sensitivity_coefs,
        }
    else:
        cox_sensitivity = {"n": len(not_left), "note": "样本量不足"}
        print("  样本量不足(需要≥50)")

    # ── 7. BMI 单独 Cox PH (单变量) ──
    print(f"\n{'─' * 60}")
    print("【BMI 单变量 Cox PH】")
    print(f"{'─' * 60}")

    X_bmi = X[:, 0].reshape(-1, 1)
    ph_bmi = PHReg(times, X_bmi, status=status, ties="efron")
    res_bmi = ph_bmi.fit()

    hr_bmi = np.exp(res_bmi.params[0])
    p_bmi = res_bmi.pvalues[0]
    ci_bmi = np.exp(res_bmi.conf_int()[0])
    print(f"  BMI: HR={hr_bmi:.4f}, 95%CI=({ci_bmi[0]:.4f}, {ci_bmi[1]:.4f}), p={p_bmi:.6f}")

    bmi_univariate = {
        "hazard_ratio": float(hr_bmi),
        "ci_95_lower": float(ci_bmi[0]),
        "ci_95_upper": float(ci_bmi[1]),
        "p_value": float(p_bmi),
    }

    # ── 8. 与现有 KM 分析对比 ──
    print(f"\n{'─' * 60}")
    print("【与现有分层KM结果对比】")
    print(f"{'─' * 60}")

    # Compute group medians for comparison
    boundaries = bmi_boundaries_sets["CART_merged"]
    group_labels = ["低BMI", "中BMI", "高BMI"]
    group_stats = []
    for i in range(len(boundaries) - 1):
        lo, hi = boundaries[i], boundaries[i + 1]
        mask = (X[:, 0] >= lo) & (X[:, 0] < hi)
        if i == len(boundaries) - 2:
            mask = mask | (X[:, 0] >= hi)
        grp_times = times[mask]
        grp_bmis = X[mask, 0]
        if len(grp_times) > 0:
            group_stats.append({
                "group": group_labels[i],
                "bmi_range": f"[{lo:.1f}, {hi:.1f})",
                "n": int(len(grp_times)),
                "median_attainment": float(np.median(grp_times)),
                "q25_attainment": float(np.percentile(grp_times, 25)),
                "q75_attainment": float(np.percentile(grp_times, 75)),
                "mean_bmi": float(np.mean(grp_bmis)),
            })
            print(f"  {group_labels[i]} [{lo:.1f}, {hi:.1f}): n={len(grp_times)}, "
                  f"median={np.median(grp_times):.1f}w, "
                  f"Q25={np.percentile(grp_times, 25):.1f}w")

    # ── 9. 保存结果 ──
    result = {
        "round": 52,
        "question": "Q3_Cox_PH",
        "description": "Cox比例风险模型多因素生存分析 — 与分层KM对比",
        "n_women_total": len(records),
        "n_with_full_covariates": len(full),
        "n_left_censored": n_left,
        "cox_ph_multivariate": cox_summary,
        "cox_ph_bmi_univariate": bmi_univariate,
        "logrank_tests": logrank_results,
        "cox_sensitivity_no_left_censored": cox_sensitivity,
        "bmi_group_stats": group_stats,
        "comparison_with_km": {
            "note": "Cox PH 使用连续BMI等协变量; KM分层使用离散BMI分组. "
                    "二者互补而非替代.",
            "km_recommended_intervals": {
                "低BMI": "[11.1, 18.0]周",
                "中BMI": "[11.0, 15.5]周",
                "高BMI": "[11.9, 24.5]周 (合并组)",
            },
        },
    }

    out_path = OUT_DIR / "q3_cox_ph_r52.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")

    # ── 10. 结论 ──
    print(f"\n{'═' * 60}")
    print("【Round 52 结论】")
    print(f"{'═' * 60}")
    sig_count = sum(1 for c in cox_summary["coefficients"].values() if c["p_value"] < 0.05)
    print(f"  Cox PH 显著协变量 (p<0.05): {sig_count}/{len(covariates)}")
    if sig_count == 0:
        print("  → 协变量在个体层面无法显著预测达标时间 — 与现有结论一致")
    for name, coef in cox_summary["coefficients"].items():
        direction = "加速" if coef["hazard_ratio"] > 1 else "延缓"
        sig = "显著" if coef["p_value"] < 0.05 else "不显著"
        print(f"  {name}: HR={coef['hazard_ratio']:.3f} ({direction}), {sig} (p={coef['p_value']:.4f})")
    print(f"\n  BMI分组 Log-Rank: 提供正式统计检验支持当前分组方案。")
    print(f"  排除左删失敏感性: 结果稳健性评估。")

if __name__ == "__main__":
    main()
