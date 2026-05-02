"""
C题 Q2 左删失修正模型 — 长周期实验 Round 15
基于 Round 14 发现: 10w=0 外推系统性低估达标时间(mean=-2.28w)
修正策略:
  1. 两种估计提供区间: 下限(10w=0外推) + 上限(首次观测时间, first_obs)
  2. 基于实际增长率的估计 (0.0036/w 向后外推)
  3. 比较三种估计对分组和推荐时点的影响
  4. 为最终论文提供区间建议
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

def estimate_attainment_multi(wk_sorted, yc_sorted, growth_rate_median=0.0036):
    """
    返回三种左删失估计:
      lower: Y(10w)=0 线性外推 (原方法, 系统性低估)
      upper: 首次观测时间 (保守上限)
      growth: 基于实际增长率中位数的向后外推
    """
    above = yc_sorted >= 0.04
    if not np.any(above):
        return None, None, None

    first_above_idx = np.where(above)[0][0]

    if first_above_idx == 0:
        # 左删失: 首次检测已达标
        first_wk = wk_sorted[0]
        first_yc = yc_sorted[0]

        # 下限: 10w=0
        if first_yc > 0.04:
            lower = 10 + 0.04 * (first_wk - 10) / first_yc
        else:
            lower = first_wk
        lower = float(np.clip(lower, 10, first_wk))

        # 上限: 首次观测时间
        upper = float(first_wk)

        # 基于增长率: 从首次观测值向后外推
        # 用中位增长率估计从首次达标到首次观测所需的周数
        # 即: first_yc - 0.04 = growth_rate * (first_wk - growth_attainment)
        if growth_rate_median > 0:
            growth_attain = first_wk - (first_yc - 0.04) / growth_rate_median
            growth_attain = float(np.clip(growth_attain, 10, first_wk))
        else:
            growth_attain = float(first_wk)

        return lower, upper, growth_attain
    else:
        # 非左删失: 插值 (三种方法结果相同)
        w0, w1 = wk_sorted[first_above_idx - 1], wk_sorted[first_above_idx]
        y0, y1 = yc_sorted[first_above_idx - 1], yc_sorted[first_above_idx]
        if y1 - y0 > 0:
            t = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0)
            t = max(10, t)
        else:
            t = w1
        t = float(t)
        return t, t, t  # 三种估计一致

def main():
    np.random.seed(42)
    print("=" * 60)
    print("C题 Q2 左删失修正模型 -- Round 15")
    print("=" * 60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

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

    print(f"孕妇总数: {len(women)}")

    # ── 各孕妇三种估计 ──
    records = []
    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        idx = np.argsort(wk_arr)
        wk_sorted, yc_sorted = wk_arr[idx], yc_arr[idx]

        lower, upper, growth_est = estimate_attainment_multi(wk_sorted, yc_sorted)
        if lower is not None:
            records.append({
                "pid": pid, "bmi": w["bmi"],
                "attainment_lower": lower,
                "attainment_upper": upper,
                "attainment_growth": growth_est,
                "left_censored": (lower != upper),  # 三种方法结果不一致 => 左删失
            })

    print(f"有效孕妇: {len(records)}")
    n_censored = sum(1 for r in records if r["left_censored"])
    print(f"左删失: {n_censored}/{len(records)} = {n_censored/len(records)*100:.1f}%")

    # ── 三种估计的总体比较 ──
    lower_arr = np.array([r["attainment_lower"] for r in records])
    upper_arr = np.array([r["attainment_upper"] for r in records])
    growth_arr = np.array([r["attainment_growth"] for r in records])

    print(f"\n{'─'*60}")
    print("【三种估计总体比较】")
    print(f"{'─'*60}")
    print(f"  {'估计方法':>20} | {'中位':>6} | {'Q25':>6} | {'Q75':>6} | {'均值':>6}")
    print(f"  {'-'*50}")
    print(f"  {'下限(10w=0)':>20} | {np.median(lower_arr):>6.1f} | "
          f"{np.percentile(lower_arr,25):>6.1f} | {np.percentile(lower_arr,75):>6.1f} | {np.mean(lower_arr):>6.1f}")
    print(f"  {'增长率(0.0036/w)':>20} | {np.median(growth_arr):>6.1f} | "
          f"{np.percentile(growth_arr,25):>6.1f} | {np.percentile(growth_arr,75):>6.1f} | {np.mean(growth_arr):>6.1f}")
    print(f"  {'上限(首次观测)':>20} | {np.median(upper_arr):>6.1f} | "
          f"{np.percentile(upper_arr,25):>6.1f} | {np.percentile(upper_arr,75):>6.1f} | {np.mean(upper_arr):>6.1f}")

    # 对左删失样本的差异
    censored_mask = np.array([r["left_censored"] for r in records])
    if censored_mask.sum() > 0:
        print(f"\n  左删失样本 (n={censored_mask.sum()}) 估计差异:")
        print(f"    下限(10w=0) 中位: {np.median(lower_arr[censored_mask]):.1f}w")
        print(f"    增长率估计 中位: {np.median(growth_arr[censored_mask]):.1f}w")
        print(f"    上限(首次) 中位: {np.median(upper_arr[censored_mask]):.1f}w")

    # ── 对各BMI组的影响 ──
    print(f"\n{'─'*60}")
    print("【对各BMI组的影响 (CART边界: 29.0, 37.1)】")
    print(f"{'─'*60}")

    bmi_arr = np.array([r["bmi"] for r in records])
    group_defs = [(20.7, 29.0), (29.0, 37.1), (37.1, 46.7)]

    groups_corrected = []
    for lo, hi in group_defs:
        mask = (bmi_arr >= lo) & (bmi_arr < hi)
        if mask.sum() < 3:
            continue

        l_grp = lower_arr[mask]
        u_grp = upper_arr[mask]
        g_grp = growth_arr[mask]

        # 推荐时点: 区间估计
        rec_lower = np.percentile(l_grp, 25)
        rec_upper = np.percentile(u_grp, 95)
        rec_lower_g = np.percentile(g_grp, 25)
        rec_upper_g = np.percentile(g_grp, 95)

        group_info = {
            "bmi_range": f"[{lo:.1f}, {hi:.1f})",
            "n": int(mask.sum()),
            "lower(10w=0)": {
                "median": float(np.median(l_grp)),
                "q25": float(np.percentile(l_grp, 25)),
                "q75": float(np.percentile(l_grp, 75)),
            },
            "upper(first_obs)": {
                "median": float(np.median(u_grp)),
                "q25": float(np.percentile(u_grp, 25)),
                "q75": float(np.percentile(u_grp, 75)),
            },
            "growth_based": {
                "median": float(np.median(g_grp)),
                "q25": float(np.percentile(g_grp, 25)),
                "q75": float(np.percentile(g_grp, 75)),
            },
            "recommended_interval_lower_bound": {
                "method": "P25 of lower estimate",
                "week": float(rec_lower),
            },
            "recommended_interval_upper_bound": {
                "method": "P95 of upper estimate",
                "week": float(rec_upper),
            },
            "recommended_interval_growth": {
                "method": "P25-P95 of growth estimate",
                "lower": float(rec_lower_g),
                "upper": float(rec_upper_g),
            },
        }
        groups_corrected.append(group_info)

        print(f"\n  BMI {group_info['bmi_range']}: n={group_info['n']}")
        print(f"    下限(10w=0):      median={np.median(l_grp):.1f}w, "
              f"[P25={np.percentile(l_grp,25):.1f}, P75={np.percentile(l_grp,75):.1f}]")
        print(f"    增长率估计:       median={np.median(g_grp):.1f}w, "
              f"[P25={np.percentile(g_grp,25):.1f}, P75={np.percentile(g_grp,75):.1f}]")
        print(f"    上限(首次观测):   median={np.median(u_grp):.1f}w, "
              f"[P25={np.percentile(u_grp,25):.1f}, P75={np.percentile(u_grp,75):.1f}]")
        print(f"    推荐区间: [{rec_lower:.1f}, {rec_upper:.1f}]w (P25下限-P95上限)")

    # ── 与原始结果对比 ──
    print(f"\n{'─'*60}")
    print("【与 Round 5/12 原始结果对比】")
    print(f"{'─'*60}")
    print(f"  Round 5 原报告: median=11.6w (10w=0外推)")
    print(f"  Round 15 修正: 下限中位={np.median(lower_arr):.1f}w, "
          f"上限中位={np.median(upper_arr):.1f}w, "
          f"增长率中位={np.median(growth_arr):.1f}w")
    print(f"  差异: 真实达标时间可能位于 [{np.median(lower_arr):.1f}, {np.median(upper_arr):.1f}]w 之间")
    delta = np.median(upper_arr) - np.median(lower_arr)
    print(f"  中位不确定区间宽度: {delta:.1f}w")

    # ── 最终推荐 ──
    print(f"\n{'─'*60}")
    print("【最终推荐】")
    print(f"{'─'*60}")
    print(f"  基于增长率估计: 中位达标 {np.median(growth_arr):.1f}w")
    print(f"  推荐使用区间估计: 下限=10w=0外推P25 ~ 上限=首次观测P95")
    print(f"  CART分割点 29.0 和 37.1 仍然有效, 但各组达标时间需上调")

    # ── 保存结果 ──
    result = {
        "round": 15,
        "question": "Q2 corrected left-censoring",
        "description": "基于Round 14轨迹验证的左删失修正",
        "key_finding_round14": "10w=0外推系统性低估达标时间 mean=-2.28w, RMSE=2.93w",
        "n_women": len(records),
        "n_left_censored": n_censored,
        "comparison_by_method": {
            "lower_10w0": {
                "median": float(np.median(lower_arr)),
                "q25": float(np.percentile(lower_arr, 25)),
                "q75": float(np.percentile(lower_arr, 75)),
                "mean": float(np.mean(lower_arr)),
                "note": "Original method — systematically underestimates",
            },
            "growth_based": {
                "median": float(np.median(growth_arr)),
                "q25": float(np.percentile(growth_arr, 25)),
                "q75": float(np.percentile(growth_arr, 75)),
                "mean": float(np.mean(growth_arr)),
                "growth_rate_used": 0.0036,
                "note": "Based on actual median growth rate from non-censored women",
            },
            "upper_first_obs": {
                "median": float(np.median(upper_arr)),
                "q25": float(np.percentile(upper_arr, 25)),
                "q75": float(np.percentile(upper_arr, 75)),
                "mean": float(np.mean(upper_arr)),
                "note": "Conservative upper bound (first observation time)",
            },
        },
        "groups_corrected": groups_corrected,
        "recommendation": (
            f"报告 NIPT 推荐时点时应使用区间 [P25_lower, P95_upper], "
            f"而非单点估计. 总体中位达标在 {np.median(lower_arr):.1f}~{np.median(upper_arr):.1f}w 之间, "
            f"基于增长率的最佳估计为 {np.median(growth_arr):.1f}w."
        ),
        "paper_update_required": "Q2和Q3的结果表、论文中的达标时间数字需要更新为区间估计",
        "previous_round5_results_invalidated": True,
    }

    out_path = OUT_DIR / "q2_corrected_leftcensoring.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")
    print(f"\nRound 15 左删失修正完成 ✅")

if __name__ == "__main__":
    main()
