"""
左删失深度分析 — Round 56

目标:
1. 按 BMI 组统计左删失比例
2. Cox PH 分层左删失状态
3. 形式化边界估计 (Manski 风格)
4. 检查左删失与时间依赖性 BMI 效应的关系
"""
import json, warnings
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


def estimate_attainment(weeks, yconc, extrapolate_weeks=10):
    """Estimate attainment week.
    If left_censored, use extrapolate_weeks as assumed starting point.
    """
    wk = np.array(weeks)
    yc = np.array(yconc)
    idx = np.argsort(wk)
    wk_s, yc_s = wk[idx], yc[idx]
    above = yc_s >= 0.04
    if not np.any(above):
        return np.nan, True
    fa = np.where(above)[0][0]
    if fa == 0:
        att = extrapolate_weeks + 0.04 * max(wk_s[0] - extrapolate_weeks, 0.1) / max(yc_s[0], 0.001)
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
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    h2i = {h: i for i, h in enumerate(headers)}

    women = defaultdict(lambda: {"weeks": [], "yconc": [], "bmi": None,
                                  "age": None, "height": None, "weight": None})
    for row in rows[1:]:
        pid = str(row[1]) if row[1] is not None else None
        wk = parse_weeks(row[h2i.get("检测孕周", 9)]) if "检测孕周" in h2i else np.nan
        yc = row[h2i["Y染色体浓度"]]
        bmi = row[h2i["孕妇BMI"]]
        age = row[h2i.get("孕妇年龄", 2)]
        ht = row[h2i.get("身高", 3)]
        wt = row[h2i.get("体重", 4)]
        if pid and not np.isnan(wk) and yc is not None and bmi is not None:
            women[pid]["weeks"].append(wk)
            women[pid]["yconc"].append(float(yc))
            women[pid]["bmi"] = float(bmi)
            women[pid]["age"] = float(age) if (age is not None and not (isinstance(age, float) and np.isnan(age))) else np.nan
            women[pid]["height"] = float(ht) if (ht is not None and not (isinstance(ht, float) and np.isnan(ht))) else np.nan
            women[pid]["weight"] = float(wt) if (wt is not None and not (isinstance(wt, float) and np.isnan(wt))) else np.nan
    return dict(women)


def main():
    print("=" * 60)
    print("左删失深度分析 — Round 56")
    print("=" * 60)

    women = load_data()
    print(f"总孕妇数: {len(women)}")

    # ═══ 1. Standard attainment estimates ═══
    records = []
    for pid, w in women.items():
        att, lc = estimate_attainment(w["weeks"], w["yconc"])
        if not np.isnan(att):
            records.append({
                "pid": pid, "bmi": w["bmi"],
                "age": w["age"], "height": w["height"], "weight": w["weight"],
                "attainment": att, "left_censored": lc,
                "first_wk": min(w["weeks"]), "first_yc": w["yconc"][np.argmin(w["weeks"])],
            })

    full = [r for r in records if not (np.isnan(r["age"]) or np.isnan(r["height"]) or np.isnan(r["weight"]))]
    print(f"完整协变量样本: {len(full)}")

    # BMI groups
    boundaries = [20.7, 29.0, 37.1, 46.7]
    group_labels = ["低BMI", "中BMI", "高BMI"]

    # ═══ 2. Left-censoring by BMI group ═══
    print(f"\n{'─' * 60}")
    print("【左删失比例按BMI组】")
    print(f"{'─' * 60}")

    lc_by_group = {}
    for i in range(len(boundaries) - 1):
        lo, hi = boundaries[i], boundaries[i + 1]
        grp = [r for r in full if lo <= r["bmi"] < hi]
        n_lc = sum(1 for r in grp if r["left_censored"])
        med_att = np.median([r["attainment"] for r in grp])
        med_first_wk = np.median([r["first_wk"] for r in grp])
        med_first_yc = np.median([r["first_yc"] for r in grp])
        pct = 100 * n_lc / len(grp) if grp else 0
        lc_by_group[group_labels[i]] = {
            "n": len(grp), "n_left_censored": n_lc, "pct": round(pct, 1),
            "median_attainment": round(med_att, 1),
            "median_first_week": round(med_first_wk, 1),
            "median_first_yconc": round(med_first_yc, 4),
        }
        print(f"  {group_labels[i]} [{lo}, {hi}): n={len(grp)}, "
              f"左删失={n_lc}/{len(grp)} ({pct:.1f}%), "
              f"首检中位={med_first_wk:.1f}w, 首检中位浓度={med_first_yc:.4f}")

    # ═══ 3. Cox PH stratified by left-censoring ═══
    print(f"\n{'─' * 60}")
    print("【Cox PH 分层左删失状态】")
    print(f"{'─' * 60}")

    from statsmodels.duration.hazard_regression import PHReg

    times = np.array([r["attainment"] for r in full])
    status = np.ones(len(full))
    X = np.column_stack([
        np.array([r["bmi"] for r in full]),
        np.array([r["age"] for r in full]),
        np.array([r["height"] for r in full]),
        np.array([r["weight"] for r in full]),
    ])
    lc_status = np.array([r["left_censored"] for r in full], dtype=int)

    # Stratified: separate baseline hazard for left-censored vs not
    from statsmodels.duration.hazard_regression import PHReg as PHReg2

    try:
        strata = lc_status  # 0=not left-censored, 1=left-censored
        ph_strat = PHReg2(times, X, status=status, strata=strata, ties="efron")
        res_strat = ph_strat.fit()
        print(f"  分层Cox PH (按左删失): LL={res_strat.llf:.4f}")
        cov_names = ["BMI", "年龄", "身高", "体重"]
        stratified_results = {}
        for i, name in enumerate(cov_names):
            hr = np.exp(res_strat.params[i])
            p = res_strat.pvalues[i]
            ci_lo, ci_hi = np.exp(res_strat.conf_int()[i])
            print(f"    {name}: HR={hr:.4f}, 95%CI=({ci_lo:.4f}, {ci_hi:.4f}), p={p:.4f}")
            stratified_results[name] = {
                "hr": float(hr), "ci_lower": float(ci_lo), "ci_upper": float(ci_hi), "p": float(p),
            }

        # Compare with non-stratified
        ph_nostrat = PHReg2(times, X, status=status, ties="efron")
        res_nostrat = ph_nostrat.fit()
        lr_stat = -2 * (res_nostrat.llf - res_strat.llf)
        lr_p = 1 - scipy_stats.chi2.cdf(lr_stat, 1)  # 1 extra parameter (strata)
        print(f"  似然比检验 (分层 vs 不分层): χ²={lr_stat:.4f}, p={lr_p:.4f}")
    except Exception as e:
        print(f"  分层Cox PH失败: {e}")
        stratified_results = {"error": str(e)}
        lr_stat, lr_p = None, None

    # ═══ 4. Sensitivity: different extrapolation starting points ═══
    print(f"\n{'─' * 60}")
    print("【外推起点敏感性 — 不同假定】")
    print(f"{'─' * 60}")

    extrap_weeks_options = [8, 9, 10, 11, 12]
    sensitivity = {}

    for ew in extrap_weeks_options:
        recs = []
        for pid, w in women.items():
            att, lc = estimate_attainment(w["weeks"], w["yconc"], extrapolate_weeks=ew)
            if not np.isnan(att):
                recs.append({"bmi": w["bmi"], "attainment": att})

        full_ew = [r for r in recs]
        times_ew = np.array([r["attainment"] for r in full_ew])

        # BMI univariate Cox PH
        X_bmi = np.array([r["bmi"] for r in full_ew]).reshape(-1, 1)
        try:
            ph = PHReg(times_ew, X_bmi, status=np.ones(len(full_ew)), ties="efron")
            res = ph.fit()
            hr = float(np.exp(res.params[0]))
            p = float(res.pvalues[0])
        except:
            hr, p = None, None

        # Group medians
        grp_medians = {}
        for i in range(len(boundaries) - 1):
            lo, hi = boundaries[i], boundaries[i + 1]
            grp = [r for r in full_ew if lo <= r["bmi"] < hi]
            grp_medians[group_labels[i]] = round(float(np.median([r["attainment"] for r in grp])), 1)

        sensitivity[ew] = {
            "n": len(full_ew), "bmi_hr": hr, "bmi_p": p,
            "group_medians": grp_medians,
        }
        print(f"  外推起点={ew}w: HR={hr:.4f}(p={p:.4f}), "
              f"低BMI中位={grp_medians.get('低BMI','?')}w, "
              f"高BMI中位={grp_medians.get('高BMI','?')}w")

    # ═══ 5. Left-censoring and time-dependent BMI effect ═══
    print(f"\n{'─' * 60}")
    print("【左删失与时间依赖性BMI效应】")
    print(f"{'─' * 60}")

    # Compare: not left-censored subpopulation
    not_lc = [r for r in full if not r["left_censored"]]
    print(f"  非左删失: {len(not_lc)}/{len(full)}")
    if len(not_lc) >= 30:
        times_nl = np.array([r["attainment"] for r in not_lc])
        X_nl = np.column_stack([
            np.array([r["bmi"] for r in not_lc]),
            np.array([r["age"] for r in not_lc]),
            np.array([r["height"] for r in not_lc]),
            np.array([r["weight"] for r in not_lc]),
        ])
        ph_nl = PHReg(times_nl, X_nl, status=np.ones(len(not_lc)), ties="efron")
        res_nl = ph_nl.fit()
        for i, name in enumerate(["BMI", "年龄", "身高", "体重"]):
            hr = np.exp(res_nl.params[i])
            p = res_nl.pvalues[i]
            print(f"    非左删失 {name}: HR={hr:.4f}, p={p:.4f}")
    else:
        print(f"  非左删失样本量不足 ({len(not_lc)} < 30)")

    # ═══ 6. Summary ═══
    print(f"\n{'═' * 60}")
    print("【Round 56 左删失分析结论】")
    print(f"{'═' * 60}")

    # Build result
    result = {
        "round": 56,
        "question": "left_censoring_depth",
        "n_total": len(full),
        "n_left_censored_total": sum(1 for r in full if r["left_censored"]),
        "lc_by_bmi_group": lc_by_group,
        "cox_stratified_by_lc": {
            "fitted": "error" not in stratified_results,
            "results": stratified_results,
            "lr_vs_nostrat": {"stat": lr_stat, "p": lr_p} if lr_stat is not None else None,
        },
        "extrapolation_sensitivity": sensitivity,
        "not_left_censored_analysis": {
            "n": len(not_lc),
            "note": "样本量不足以拟合多变量Cox PH" if len(not_lc) < 30 else "已拟合",
        },
    }

    out_path = OUT_DIR / "left_censoring_depth_r56.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"结果已保存: {out_path}")


if __name__ == "__main__":
    main()
