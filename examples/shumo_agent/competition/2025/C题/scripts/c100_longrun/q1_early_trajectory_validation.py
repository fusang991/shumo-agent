"""
C题 Q1 早期轨迹验证 — 长周期实验 Round 14
验证左删失外推假设: 利用早期检测(Y<4%)孕妇的实际数据估计Y浓度增长轨迹
覆盖:
  1. 筛选首次检测<12周且Y<4%的孕妇 (非左删失早期数据)
  2. 估计这些孕妇的实际早期增长率
  3. 比较实际增长与10w=0外推假设的差异
  4. 看是否支持/拒绝当前外推假设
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

def main():
    np.random.seed(42)
    print("=" * 60)
    print("C题 Q1 早期轨迹验证 -- Round 14")
    print("=" * 60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

    # 加载所有数据
    women = defaultdict(lambda: {"weeks": [], "yconc": [], "bmi": None, "pid": None})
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
            women[pid]["pid"] = pid

    print(f"孕妇总数: {len(women)}")

    # ═══════════════════════════════════════
    # Part 1: 早期非达标孕妇分析
    # ═══════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【Part 1】首次检测<12周且Y<4%的孕妇分析")
    print(f"{'─'*60}")

    early_below = []   # 首次<12周且Y<4%
    left_censored_early = []  # 首次<12周但Y>=4%

    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        idx = np.argsort(wk_arr)
        wk_sorted, yc_sorted = wk_arr[idx], yc_arr[idx]

        first_wk = wk_sorted[0]
        first_yc = yc_sorted[0]

        if first_wk <= 12:
            if first_yc < 0.04:
                early_below.append({
                    "pid": pid, "bmi": w["bmi"],
                    "first_week": first_wk, "first_yconc": first_yc,
                    "weeks": wk_sorted.tolist(), "yconc": yc_sorted.tolist(),
                })
            else:
                left_censored_early.append({
                    "pid": pid, "bmi": w["bmi"],
                    "first_week": first_wk, "first_yconc": first_yc,
                    "weeks": wk_sorted.tolist(), "yconc": yc_sorted.tolist(),
                })

    print(f"  首次检测<12w且Y<4% (早期非达标): {len(early_below)} 孕妇")
    print(f"  首次检测<12w但Y>=4% (早期左删失): {len(left_censored_early)} 孕妇")

    if early_below:
        first_weeks = np.array([r["first_week"] for r in early_below])
        first_ycs = np.array([r["first_yconc"] for r in early_below])
        print(f"\n  这些孕妇的首次检测:")
        print(f"    孕周范围: [{first_weeks.min():.1f}, {first_weeks.max():.1f}]")
        print(f"    Y浓度范围: [{first_ycs.min():.4f}, {first_ycs.max():.4f}]")
        print(f"    中位首次Y浓度: {np.median(first_ycs):.4f}")
        print(f"    BMI范围: [{np.array([r['bmi'] for r in early_below]).min():.1f}, "
              f"{np.array([r['bmi'] for r in early_below]).max():.1f}]")

        # 检查这些孕妇的后续轨迹
        has_followup = [r for r in early_below if len(r["weeks"]) >= 2]
        print(f"\n  有后续检测的孕妇: {len(has_followup)}")
        for r in has_followup[:10]:
            wks = r["weeks"]
            ycs = r["yconc"]
            # 后续是否达标?
            later_above = any(y >= 0.04 for y in ycs[1:])
            later_attainment_week = None
            if later_above:
                for w, y in zip(wks[1:], ycs[1:]):
                    if y >= 0.04:
                        later_attainment_week = w
                        break
            growth_rate_per_week = (ycs[1] - ycs[0]) / (wks[1] - wks[0]) if len(wks) >= 2 else None
            print(f"    {r['pid']}: 首检{wks[0]:.1f}w Y={ycs[0]:.4f}, "
                  f"后续达标={later_attainment_week}w, "
                  f"增长率={growth_rate_per_week:.4f}/w" if growth_rate_per_week else "")

    # ═══════════════════════════════════════
    # Part 2: 与10w=0外推假设的比较
    # ═══════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【Part 2】与实际数据 vs 10w=0外推假设比较")
    print(f"{'─'*60}")

    # 对于早期非达标且有后续达标的孕妇, 比较:
    # a) 实际达标时间 (通过插值)
    # b) 用10w=0假设估计的达标时间
    # c) 用10w=0.01假设估计的达标时间

    comparisons = []
    for r in early_below:
        if len(r["weeks"]) < 2:
            continue
        wks = np.array(r["weeks"])
        ycs = np.array(r["yconc"])

        # 实际达标时间 (如果后续达标)
        actual_attainment = None
        above = ycs >= 0.04
        if np.any(above[1:]):  # 后续达标 (排除首次)
            first_above = np.where(above)[0][0]
            if first_above >= 1:
                w0, w1 = wks[first_above - 1], wks[first_above]
                y0, y1 = ycs[first_above - 1], ycs[first_above]
                if y1 - y0 > 0:
                    actual_attainment = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0)

        if actual_attainment is None:
            continue

        # 用首次检测+10w=0外推估计
        first_wk = wks[0]
        first_yc = ycs[0]
        est_10w_0 = 10 + (0.04 - 0) * (first_wk - 10) / (first_yc - 0) if first_yc > 0 else None
        est_10w_1pct = 10 + (0.04 - 0.01) * (first_wk - 10) / (first_yc - 0.01) if first_yc > 0.01 else None

        comparisons.append({
            "pid": r["pid"],
            "bmi": r["bmi"],
            "first_week": first_wk,
            "first_yconc": first_yc,
            "actual_attainment": actual_attainment,
            "estimate_10w_0": est_10w_0,
            "estimate_10w_1pct": est_10w_1pct,
            "error_10w_0": (est_10w_0 - actual_attainment) if est_10w_0 else None,
            "error_10w_1pct": (est_10w_1pct - actual_attainment) if est_10w_1pct else None,
        })

    if comparisons:
        actuals = np.array([c["actual_attainment"] for c in comparisons])
        est0 = np.array([c["estimate_10w_0"] for c in comparisons if c["estimate_10w_0"]])
        est1 = np.array([c["estimate_10w_1pct"] for c in comparisons if c["estimate_10w_1pct"]])
        err0 = np.array([c["error_10w_0"] for c in comparisons if c["error_10w_0"]])
        err1 = np.array([c["error_10w_1pct"] for c in comparisons if c["error_10w_1pct"]])
        c0_count = len(est0)
        c1_count = len(est1)

        print(f"\n  可比较孕妇: {len(comparisons)}")
        print(f"  实际达标时间: {np.median(actuals):.1f}w")
        print(f"  10w=0估计偏差: mean={np.mean(err0):+.2f}w, "
              f"median={np.median(err0):+.2f}w, "
              f"RMSE={np.sqrt(np.mean(err0**2)):.2f}w")
        print(f"  10w=0.01估计偏差: mean={np.mean(err1):+.2f}w, "
              f"median={np.median(err1):+.2f}w"
              if len(err1) > 0 else "  10w=0.01: 无有效估计")

        # 偏差方向: 偏高(overestimate)还是偏低(underestimate)？
        over_0 = np.mean(err0 > 0)
        under_0 = np.mean(err0 < 0)
        print(f"  10w=0: {over_0*100:.0f}% 高估, {under_0*100:.0f}% 低估")

        print(f"\n  详细比较 (前15):")
        for c in comparisons[:15]:
            e0_str = f"{c['error_10w_0']:+.2f}" if c['error_10w_0'] is not None else "N/A"
            e1_str = f"{c['error_10w_1pct']:+.2f}" if c['error_10w_1pct'] is not None else "N/A"
            print(f"    {c['pid']}: 实际={c['actual_attainment']:.1f}w, "
                  f"10w=0={c['estimate_10w_0']:.1f}w({e0_str}), "
                  f"10w=0.01={c['estimate_10w_1pct']:.1f}w({e1_str})")
    else:
        print("\n  无可比较的孕妇 (无早期非达标+后续达标数据)")

    # ═══════════════════════════════════════
    # Part 3: 所有非左删失达标的增长率分析
    # ═══════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【Part 3】所有非左删失达标的实际增长率分析")
    print(f"{'─'*60}")

    all_growth_rates = []
    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        idx = np.argsort(wk_arr)
        wk_sorted, yc_sorted = wk_arr[idx], yc_arr[idx]

        # 找首次达标前的连续观测
        above = yc_sorted >= 0.04
        first_above_idx = np.where(above)[0][0] if np.any(above) else -1

        if first_above_idx >= 1:
            # 首检未达标, 后续达标 → 可计算增长率
            # 用所有达标前观测 + 首次达标观测
            pre_idx = first_above_idx + 1
            pre_wks = wk_sorted[:pre_idx]
            pre_ycs = yc_sorted[:pre_idx]
            if len(pre_wks) >= 2:
                # 简单线性回归估计增长率
                A = np.column_stack([np.ones(len(pre_wks)), pre_wks - pre_wks[0]])
                coeffs, _, _, _ = np.linalg.lstsq(A, pre_ycs, rcond=None)
                growth_rate = coeffs[1]
                all_growth_rates.append({
                    "pid": pid, "bmi": w["bmi"],
                    "growth_rate_per_week": growth_rate,
                    "n_obs_pre_attainment": len(pre_wks),
                    "first_week": pre_wks[0],
                    "first_yconc": pre_ycs[0],
                    "attainment_week_est": pre_wks[0] + (0.04 - pre_ycs[0]) / growth_rate if growth_rate > 0 else None,
                })

    if all_growth_rates:
        growth_vals = np.array([g["growth_rate_per_week"] for g in all_growth_rates])
        print(f"  可估计增长率的孕妇: {len(all_growth_rates)}")
        print(f"  周增长率: median={np.median(growth_vals):.4f}, "
              f"mean={np.mean(growth_vals):.4f}, "
              f"std={np.std(growth_vals):.4f}")
        print(f"  范围: [{growth_vals.min():.4f}, {growth_vals.max():.4f}]")

        # BMI分层
        bmi_arr = np.array([g["bmi"] for g in all_growth_rates])
        for lo, hi in [(18, 25), (25, 30), (30, 35), (35, 40), (40, 50)]:
            mask = (bmi_arr >= lo) & (bmi_arr < hi)
            if mask.sum() >= 3:
                print(f"    BMI [{lo}, {hi}): n={mask.sum()}, "
                      f"增长率中位={np.median(growth_vals[mask]):.4f}/w")

        # 对比: 用实际增长率 vs 10w=0外推
        print(f"\n  增长率 vs 10w=0外推隐含增长率:")
        implied_growth = []
        for r in all_growth_rates:
            if r["first_week"] > 10:
                implied = (r["first_yconc"]) / (r["first_week"] - 10)
                implied_growth.append(implied)
        if implied_growth:
            ig = np.array(implied_growth)
            print(f"    实际增长率中位: {np.median(growth_vals):.4f}/w")
            print(f"    10w=0外推隐含增长率中位: {np.median(ig):.4f}/w")
            print(f"    比率: {np.median(growth_vals) / np.median(ig) if np.median(ig) > 0 else 'N/A':.2f}")

    # ═══════════════════════════════════════
    # 保存结果
    # ═══════════════════════════════════════
    result = {
        "round": 14,
        "question": "Q1 early trajectory validation",
        "n_women": len(women),
        "early_below_12w_count": len(early_below),
        "left_censored_early_count": len(left_censored_early),
        "early_trajectory_validation": {
            "n_with_actual_vs_estimate": len(comparisons),
            "actual_median_attainment": float(np.median(actuals)) if comparisons else None,
            "estimate_10w_0_rmse": float(np.sqrt(np.mean(err0**2))) if len(err0) > 0 else None,
            "estimate_10w_0_mean_bias": float(np.mean(err0)) if len(err0) > 0 else None,
            "estimate_10w_0_median_bias": float(np.median(err0)) if len(err0) > 0 else None,
            "estimate_10w_1pct_mean_bias": float(np.mean(err1)) if len(err1) > 0 else None,
            "pct_overestimated_10w_0": float(np.mean(err0 > 0)) if len(err0) > 0 else None,
        },
        "growth_rate_analysis": {
            "n_with_growth_estimate": len(all_growth_rates),
            "median_growth_per_week": float(np.median(growth_vals)) if len(growth_vals) > 0 else None,
            "mean_growth_per_week": float(np.mean(growth_vals)) if len(growth_vals) > 0 else None,
            "std_growth_per_week": float(np.std(growth_vals)) if len(growth_vals) > 0 else None,
        },
        "key_findings": [
            f"早期非达标(首次<12w且Y<4%)孕妇: {len(early_below)}人 — 可用于验证早期轨迹",
            f"10w=0外推偏差: "
            + (f"mean={np.mean(err0):+.2f}w, RMSE={np.sqrt(np.mean(err0**2)):.2f}w" if len(err0) > 0 else "N/A"),
            f"实际增长率中位: {np.median(growth_vals):.4f}/w" if len(growth_vals) > 0 else "N/A",
        ],
        "verdict": (
            "10w=0外推假设在可验证的数据点上"
            + ("表现可接受" if (len(err0) > 0 and abs(np.mean(err0)) < 1.0) else "偏差较大")
        ),
    }

    out_path = OUT_DIR / "q1_early_trajectory_validation.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")
    print(f"\nRound 14 早期轨迹验证完成 ✅")

if __name__ == "__main__":
    main()
