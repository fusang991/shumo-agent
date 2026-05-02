"""
C题 Q2 灵敏度分析 — 长周期实验 Round 12
覆盖:
  1. CART 分割点的 Bootstrap 稳定性 (1000 次重采样)
  2. 左删失外推假设的敏感性 (4 种假设)
  3. 检测误差对分割点的影响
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

def estimate_attainment(wk_sorted, yc_sorted, left_censor_assumption="linear_10w_0"):
    """
    估计达标时间，支持多种左删失假设

    Parameters
    ----------
    left_censor_assumption : str
        "linear_10w_0"  : Y(10w)=0, 线性到首次观测 (当前默认)
        "linear_10w_1pct" : Y(10w)=0.01
        "linear_10w_2pct" : Y(10w)=0.02
        "first_obs"    : 用首次观测时间作为达标时间 (上限/保守估计)
        "linear_0w_0"  : Y(0w)=0, 线性到首次观测 (最宽松估计)
    """
    above = yc_sorted >= 0.04
    if not np.any(above):
        return np.nan, True

    first_above_idx = np.where(above)[0][0]

    if first_above_idx == 0:
        # 左删失：首次检测已达标
        first_wk = wk_sorted[0]
        first_yc = yc_sorted[0]

        if left_censor_assumption == "linear_10w_0":
            # Y(10w)=0, 线性到首次观测
            if first_yc > 0.04:
                t = 10 + (0.04 - 0) * (first_wk - 10) / (first_yc - 0)
            else:
                t = first_wk  # fallback
            t = np.clip(t, 10, first_wk)
        elif left_censor_assumption == "linear_10w_1pct":
            # Y(10w)=0.01
            if first_yc > 0.01:
                t = 10 + (0.04 - 0.01) * (first_wk - 10) / (first_yc - 0.01)
            else:
                t = first_wk
            t = np.clip(t, 10, first_wk)
        elif left_censor_assumption == "linear_10w_2pct":
            if first_yc > 0.02:
                t = 10 + (0.04 - 0.02) * (first_wk - 10) / (first_yc - 0.02)
            else:
                t = first_wk
            t = np.clip(t, 10, first_wk)
        elif left_censor_assumption == "first_obs":
            # 保守估计：首次检测时间就是达标时间
            t = first_wk
        elif left_censor_assumption == "linear_0w_0":
            # 从受孕开始线性增长
            if first_yc > 0:
                t = (0.04 / first_yc) * first_wk
            else:
                t = first_wk
            t = np.clip(t, 10, first_wk)
        else:
            t = first_wk

        left_censored = True
        return float(t), left_censored
    else:
        # 插值计算达标时间
        w0, w1 = wk_sorted[first_above_idx - 1], wk_sorted[first_above_idx]
        y0, y1 = yc_sorted[first_above_idx - 1], yc_sorted[first_above_idx]
        if y1 - y0 > 0:
            t = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0)
            t = max(10, t)
        else:
            t = w1
        return float(t), False

def load_data():
    """Load male fetal data, return per-woman records"""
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
    return women

def compute_attainment_and_bmi(women, assumption):
    """Compute attainment time for each woman under a given assumption"""
    records = []
    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        idx = np.argsort(wk_arr)
        wk_sorted, yc_sorted = wk_arr[idx], yc_arr[idx]

        attainment_week, is_censored = estimate_attainment(wk_sorted, yc_sorted, assumption)
        if not np.isnan(attainment_week):
            records.append({
                "pid": pid,
                "bmi": w["bmi"],
                "attainment_week": attainment_week,
                "left_censored": is_censored,
            })
    return records

def main():
    np.random.seed(42)
    print("=" * 60)
    print("C题 Q2 灵敏度分析 -- Round 12")
    print("=" * 60)

    women = load_data()
    print(f"孕妇总数: {len(women)}")

    # ─────────────────────────────────────────────
    # Part 1: CART 分割点的 Bootstrap 稳定性
    # ─────────────────────────────────────────────
    print(f"\n{'─'*60}")
    print("【Part 1】CART 分割点 Bootstrap 稳定性 (1000 次重采样)")
    print(f"{'─'*60}")

    from sklearn.tree import DecisionTreeRegressor

    # 基准假设下的达标时间
    records_base = compute_attainment_and_bmi(women, "linear_10w_0")
    pid_list = list(set(r["pid"] for r in records_base))
    n_women = len(pid_list)
    print(f"有效孕妇: {n_women}")

    # Bootstrap 采样 (以孕妇为单位)
    n_bootstrap = 1000
    all_split_points = []

    for b in range(n_bootstrap):
        # Bootstrap 采样孕妇 (有放回)
        boot_pids = np.random.choice(pid_list, size=n_women, replace=True)
        boot_BMI = []
        boot_attain = []
        for pid in boot_pids:
            r = next(r for r in records_base if r["pid"] == pid)
            boot_BMI.append(r["bmi"])
            boot_attain.append(r["attainment_week"])

        X_boot = np.array(boot_BMI).reshape(-1, 1)
        y_boot = np.array(boot_attain)

        tree = DecisionTreeRegressor(max_depth=2, min_samples_leaf=10, random_state=b)
        tree.fit(X_boot, y_boot)

        splits = set()
        for i in range(tree.tree_.node_count):
            if tree.tree_.feature[i] >= 0:
                splits.add(round(tree.tree_.threshold[i], 1))
        all_split_points.append(splits)

    # 分析分割点出现频率
    from collections import Counter
    split_counter = Counter()
    for splits in all_split_points:
        for s in splits:
            split_counter[s] += 1

    top_splits = split_counter.most_common(15)
    print(f"\n    前15个常见分割点 (频率/{n_bootstrap}):")
    for s, count in top_splits:
        print(f"      BMI={s:.1f}: {count}次 ({count/n_bootstrap*100:.1f}%)")

    # 与原始分割点对比
    orig_splits = [29.0, 37.1, 39.2]
    print(f"\n    原始分割点: {orig_splits}")
    for s in orig_splits:
        near_count = sum(1 for sp in all_split_points if any(abs(sp_s - s) <= 1.0 for sp_s in sp))
        print(f"      BMI={s:.0f} ±1.0 范围内: {near_count}次 ({near_count/n_bootstrap*100:.1f}%)")

    # ─────────────────────────────────────────────
    # Part 2: 左删失假设敏感性
    # ─────────────────────────────────────────────
    print(f"\n{'─'*60}")
    print("【Part 2】左删失外推假设敏感性分析")
    print(f"{'─'*60}")

    assumptions = [
        ("linear_10w_0",    "Y(10w)=0 (当前默认)"),
        ("linear_10w_1pct", "Y(10w)=0.01"),
        ("linear_10w_2pct", "Y(10w)=0.02"),
        ("first_obs",       "首次观测时间 (保守上限)"),
        ("linear_0w_0",     "从受孕线性增长 (Y(0w)=0)"),
    ]

    assump_results = {}
    for key, label in assumptions:
        records = compute_attainment_and_bmi(women, key)
        attain_weeks = np.array([r["attainment_week"] for r in records])
        n_censored = sum(1 for r in records if r["left_censored"])

        median_attain = np.median(attain_weeks)
        q25 = np.percentile(attain_weeks, 25)
        q75 = np.percentile(attain_weeks, 75)
        mean_attain = np.mean(attain_weeks)
        std_attain = np.std(attain_weeks)

        # 对各组的影响
        bmi_arr = np.array([r["bmi"] for r in records])

        group_defs = [(20.7, 29.0), (29.0, 37.1), (37.1, 39.2), (39.2, 46.7)]
        group_stats = {}
        for lo, hi in group_defs:
            mask = (bmi_arr >= lo) & (bmi_arr < hi)
            if mask.sum() < 3:
                continue
            gw = attain_weeks[mask]
            gmed = np.median(gw)
            gmean = np.mean(gw)
            group_stats[f"[{lo:.1f}, {hi:.1f})"] = {
                "n": int(mask.sum()),
                "median": float(gmed),
                "mean": float(gmean),
            }

        assump_results[key] = {
            "label": label,
            "n": len(records),
            "n_left_censored": int(n_censored),
            "median_weeks": float(median_attain),
            "q25": float(q25),
            "q75": float(q75),
            "mean": float(mean_attain),
            "std": float(std_attain),
            "groups": group_stats,
        }

        print(f"\n    {label}:")
        print(f"      n={len(records)}, 左删失={n_censored}")
        print(f"      达标时间: median={median_attain:.1f}w, "
              f"q25={q25:.1f}, q75={q75:.1f}, "
              f"mean±std={mean_attain:.1f}±{std_attain:.1f}")
        for grp_name, gs in group_stats.items():
            print(f"      {grp_name}: n={gs['n']}, median={gs['median']:.1f}w")

    # ── Part 2a: 与默认假设的差异对比 ──
    print(f"\n    {'─'*40}")
    print(f"   与默认假设 (Y(10w)=0) 的差异:")
    print(f"    {'─'*40}")
    baseline = assump_results["linear_10w_0"]
    for key, res in assump_results.items():
        if key == "linear_10w_0":
            continue
        delta_median = res["median_weeks"] - baseline["median_weeks"]
        delta_mean = res["mean"] - baseline["mean"]
        max_group_delta = 0
        for grp in baseline["groups"]:
            bg = baseline["groups"].get(grp, {}).get("median", 0)
            rg = res["groups"].get(grp, {}).get("median", 0)
            if bg and rg:
                max_group_delta = max(max_group_delta, abs(rg - bg))
        print(f"    {res['label']}: "
              f"median Δ={delta_median:+.1f}w, "
              f"mean Δ={delta_mean:+.1f}w, "
              f"最大组中位Δ={max_group_delta:.1f}w")

    # ─────────────────────────────────────────────
    # Part 3: 检测误差对 CART 分割点的影响
    # ─────────────────────────────────────────────
    print(f"\n{'─'*60}")
    print("【Part 3】检测误差对 CART 分割点的联合影响")
    print(f"{'─'*60}")

    noise_levels = [0.00, 0.05, 0.10, 0.20]
    noise_split_results = {}

    for noise_level in noise_levels:
        split_collector = []
        for b in range(200):  # 200 次含噪声 bootstrap
            boot_pids = np.random.choice(pid_list, size=n_women, replace=True)
            boot_BMI = []
            boot_attain = []
            for pid in boot_pids:
                w = women[pid]
                wk_arr = np.array(w["weeks"])
                yc_arr = np.array(w["yconc"])
                idx = np.argsort(wk_arr)
                wk_sorted = wk_arr[idx]
                yc_sorted = yc_arr[idx]

                # 加噪声
                if noise_level > 0:
                    noise = np.random.normal(0, noise_level * yc_sorted, size=len(yc_sorted))
                    yc_noisy = np.clip(yc_sorted + noise, 0.005, None)
                else:
                    yc_noisy = yc_sorted

                attainment, _ = estimate_attainment(wk_sorted, yc_noisy, "linear_10w_0")
                if not np.isnan(attainment):
                    boot_BMI.append(w["bmi"])
                    boot_attain.append(attainment)

            if len(boot_BMI) < 10:
                continue

            X = np.array(boot_BMI).reshape(-1, 1)
            y = np.array(boot_attain)
            tree = DecisionTreeRegressor(max_depth=2, min_samples_leaf=10, random_state=b)
            tree.fit(X, y)

            splits = set()
            for i in range(tree.tree_.node_count):
                if tree.tree_.feature[i] >= 0:
                    splits.add(round(tree.tree_.threshold[i], 1))
            split_collector.extend(splits)

        noise_counter = Counter(split_collector)
        top5 = noise_counter.most_common(5)
        noise_split_results[f"noise_{noise_level:.2f}"] = {
            "top5_splits": [(float(s), int(c)) for s, c in top5],
        }
        print(f"\n    噪声水平 {noise_level*100:.0f}%: 前5分割点 {top5}")

    # ─────────────────────────────────────────────
    # 整合结果
    # ─────────────────────────────────────────────
    result = {
        "round": 12,
        "question": "Q2 sensitivity analysis",
        "part1_cart_bootstrap": {
            "n_bootstrap": n_bootstrap,
            "n_women": n_women,
            "top15_split_points": [(float(s), int(c)) for s, c in top_splits],
            "original_splits": orig_splits,
            "original_splits_stability": {
                str(s): {
                    "count_within_1p0": int(sum(1 for sp in all_split_points
                        if any(abs(sp_s - s) <= 1.0 for sp_s in sp))),
                    "pct_within_1p0": round(sum(1 for sp in all_split_points
                        if any(abs(sp_s - s) <= 1.0 for sp_s in sp)) / n_bootstrap * 100, 1),
                }
                for s in orig_splits
            },
        },
        "part2_left_censor_sensitivity": {
            assump: {
                "label": info["label"],
                "n": info["n"],
                "n_left_censored": info["n_left_censored"],
                "median_weeks": info["median_weeks"],
                "q25": info["q25"],
                "q75": info["q75"],
                "mean": info["mean"],
                "std": info["std"],
            }
            for assump, info in assump_results.items()
        },
        "part3_noise_joint": noise_split_results,
        "key_findings": {
            "cart_split_stability": (
                f"Top splits: {top_splits[:5]}. "
                f"Original split 29.0: {[s for s,c in top_splits if abs(s-29.0)<=1][0] if any(abs(s-29.0)<=1 for s,c in top_splits) else 'not in top'} in top15."
            ),
            "left_censor_sensitivity": (
                f"Median attainment ranges from {min(v['median_weeks'] for v in assump_results.values()):.1f}w "
                f"to {max(v['median_weeks'] for v in assump_results.values()):.1f}w across assumptions. "
                f"Group-level median shifts up to {max_group_delta:.1f}w."
            ),
        },
        "unverified_claims_status": [
            "10w Y=0 assumption shifts median by ±{:.1f}w across tested alternatives".format(
                max(abs(v['median_weeks'] - baseline['median_weeks']) for k, v in assump_results.items() if k != 'linear_10w_0')
            ),
            f"CART split 29.0 stable within ±1.0 BMI in {sum(1 for sp in all_split_points if any(abs(sp_s-29.0)<=1.0 for sp_s in sp))/n_bootstrap*100:.0f}% of bootstraps",
        ],
    }

    out_path = OUT_DIR / "sensitivity_analysis_q2.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")

    # ── 验证 ──
    print(f"\n{'='*60}")
    print("【验证】")
    print(f"{'='*60}")

    # 1. Bootstrap 稳定性检查
    most_stable = top_splits[0][0] if top_splits else "none"
    print(f"  1. 最稳定分割点: BMI={most_stable}")

    # 2. 左删失假设敏感性量化
    max_median_diff = max(
        abs(assump_results[k]["median_weeks"] - baseline["median_weeks"])
        for k in assump_results if k != "linear_10w_0"
    )
    print(f"  2. 左删失假设最大中位偏差: {max_median_diff:.1f}w")

    # 3. 交叉检查: 不同假设下的分组一致性
    print(f"  3. 不同假设下分组中位达标时间范围:")
    for grp_name in baseline["groups"]:
        vals = []
        for assump, res in assump_results.items():
            grp = res["groups"].get(grp_name, {})
            if "median" in grp:
                vals.append(grp["median"])
        if vals:
            print(f"     {grp_name}: {min(vals):.1f}-{max(vals):.1f}w (range={max(vals)-min(vals):.1f}w)")

    print(f"\nRound 12 灵敏度分析完成 ✅")

if __name__ == "__main__":
    main()
