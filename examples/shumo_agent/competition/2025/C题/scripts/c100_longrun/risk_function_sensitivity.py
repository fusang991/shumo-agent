"""
C题 风险函数敏感性分析 — 长周期实验 Round 29
=============================================
测试 Q3 风险加权优化对以下两方面的敏感性:
  1. 风险函数形式 (等距, 二次, 指数)
  2. 风险窗口划分 (保守, 当前, 激进)

验证被标记的未验证声称:
  "阶梯风险等距假设无临床依据"

如果最优 NIPT 时点跨 9 种场景保持稳定, 则"无临床依据"的技术影响有限。
如果最优时点变化大, 则需承认该假设的限制。
"""
import json
from pathlib import Path
from collections import defaultdict
import numpy as np
import openpyxl

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"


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


def compute_risk(week, cutoff_early, cutoff_late, weight_early, weight_mid, weight_late):
    """通用风险评分函数"""
    if week <= cutoff_early:
        return weight_early
    elif week <= cutoff_late:
        return weight_mid
    else:
        return weight_late


def compute_group_risk(weeks_attainment, cutoff_early, cutoff_late,
                       weights, label=""):
    """计算分组在给定风险函数下的预期风险和最优时点"""
    weight_early, weight_mid, weight_late = weights
    risks = [compute_risk(w, cutoff_early, cutoff_late,
                          weight_early, weight_mid, weight_late)
             for w in weeks_attainment]

    # 扫描候选时点
    best_week = None
    best_risk = float("inf")
    risk_profile = []

    for candidate in np.arange(10, 25, 0.5):
        # 假设在该时点检测, 计算风险
        # 如果孕妇的达标周 ≤ candidate, 则已达标, 风险为达标时的风险
        # 如果孕妇的达标周 > candidate, 则在 candidate 时检测但未达标
        # 简化: 风险 = 该孕妇达标周对应的风险 (检测时已达标)
        # 或风险 = late 风险 (检测时未达标)
        group_risk = 0
        for i, w in enumerate(weeks_attainment):
            if w <= candidate:
                group_risk += compute_risk(w, cutoff_early, cutoff_late,
                                           weight_early, weight_mid, weight_late)
            else:
                group_risk += weight_late  # 未达标, 高风险

        avg_risk = group_risk / len(weeks_attainment)
        risk_profile.append({"candidate_week": float(candidate), "avg_risk": float(avg_risk)})

        if avg_risk < best_risk:
            best_risk = avg_risk
            best_week = candidate

    return {
        "best_week": float(best_week),
        "best_risk": float(best_risk),
        "avg_risk_score": float(np.mean(risks)),
        "risk_profile": risk_profile,
    }


def main():
    print("=" * 60)
    print("C题 风险函数敏感性分析 — Round 29")
    print("=" * 60)

    # ── 加载数据 ──
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    wb.close()

    # 按孕妇聚合
    women = defaultdict(list)
    for row in rows[1:]:
        rec = {h: row[i] if i < len(row) else None for i, h in enumerate(headers)}
        pid = str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        wk = parse_weeks(rec["检测孕周"])
        yc = rec["Y染色体浓度"]
        bmi = rec["孕妇BMI"]
        if pid and not np.isnan(wk) and yc is not None \
           and not (isinstance(bmi, float) and np.isnan(bmi)) \
           and not (isinstance(yc, float) and np.isnan(yc)):
            women[pid].append({"wk": wk, "yc": float(yc), "bmi": float(bmi)})

    # 计算每孕妇的首次达标周 (Y >= 0.04)
    attainment = []
    bmis = []
    for pid, visits in women.items():
        times = sorted(visits, key=lambda x: x["wk"])
        first_above = None
        for t in times:
            if t["yc"] >= 0.04:
                first_above = t["wk"]
                break
        if first_above is not None:
            attainment.append(first_above)
            bmis.append(times[0]["bmi"])

    attainment = np.array(attainment)
    bmis = np.array(bmis)
    print(f"有效达标孕妇: {len(attainment)}")

    # 按 Q2 CART 分组
    # 使用原始 CART 分组边界: 29.0, 37.1, 39.2
    def get_group(bmi):
        if bmi < 29.0: return 0
        elif bmi < 37.1: return 1
        elif bmi < 39.2: return 2
        else: return 3

    groups = defaultdict(list)
    for i, bmi in enumerate(bmis):
        groups[get_group(bmi)].append(attainment[i])

    group_labels = {0: "[20.7, 29.0)", 1: "[29.0, 37.1)", 2: "[37.1, 39.2)", 3: "[39.2, 46.7)"}

    # ── 实验: 3 × 3 = 9 场景 ──
    risk_functions = {
        "linear": (1, 2, 3),
        "quadratic": (1, 4, 9),
        "exponential": (1, 3, 9),
    }

    cutoff_schemes = {
        "conservative": (10, 24),   # early: ≤10w, mid: 11-24w, late: ≥25w
        "current": (12, 27),        # early: ≤12w, mid: 13-27w, late: ≥28w
        "aggressive": (14, 30),     # early: ≤14w, mid: 15-30w, late: ≥31w
    }

    all_results = {}
    print(f"\n运行 9 种场景...")

    for rf_name, weights in risk_functions.items():
        for cutoff_name, (early, late) in cutoff_schemes.items():
            scene_key = f"{rf_name}_{cutoff_name}"
            scene = {"risk_function": rf_name, "cutoff_early": early,
                     "cutoff_late": late, "weights": list(weights),
                     "groups": {}}

            for gid in sorted(groups.keys()):
                if len(groups[gid]) < 3:
                    continue
                result = compute_group_risk(
                    groups[gid], early, late, weights,
                    label=f"{group_labels[gid]}")
                scene["groups"][group_labels[gid]] = {
                    "n": len(groups[gid]),
                    "best_week": result["best_week"],
                    "best_risk": result["best_risk"],
                    "avg_risk_score": result["avg_risk_score"],
                }

            all_results[scene_key] = scene
            print(f"  {scene_key}: ", end="")
            for gl, gd in scene["groups"].items():
                print(f"{gl}→{gd['best_week']:.1f}w ", end="")
            print()

    # ── 稳定性评估 ──
    print(f"\n{'='*60}")
    print("稳定性评估")
    print(f"{'='*60}")

    stability = {"group_rank_stable": True, "max_week_deviation": 0, "details": []}

    # 每组最优周数的跨场景变异
    for gid in sorted(groups.keys()):
        gl = group_labels[gid]
        best_weeks = []
        for scene_key, scene in all_results.items():
            if gl in scene["groups"]:
                best_weeks.append(scene["groups"][gl]["best_week"])

        if best_weeks:
            mean_w = np.mean(best_weeks)
            std_w = np.std(best_weeks)
            min_w = min(best_weeks)
            max_w = max(best_weeks)
            stability["details"].append({
                "group": gl, "n": len(groups[gid]),
                "mean_week": float(mean_w), "std_week": float(std_w),
                "min_week": float(min_w), "max_week": float(max_w),
                "range": float(max_w - min_w),
                "all_weeks": {k: v["groups"].get(gl, {}).get("best_week", None)
                              for k, v in all_results.items()
                              if gl in v.get("groups", {})},
            })
            stability["max_week_deviation"] = max(stability["max_week_deviation"],
                                                  max_w - min_w)

    # 判断稳定性: 最大偏差 < 4w 认为稳健
    if stability["max_week_deviation"] < 4:
        stability["conclusion"] = "稳健: 风险函数形式对最优时点影响有限"
    else:
        stability["conclusion"] = "敏感: 风险函数形式显著改变最优时点"

    for d in stability["details"]:
        print(f"  {d['group']}: 最优时点跨 9 场景 = "
              f"{d['min_week']:.1f}~{d['max_week']:.1f}w "
              f"(μ={d['mean_week']:.1f}, σ={d['std_week']:.2f})")

    print(f"\n结论: {stability['conclusion']}")
    print(f"最大偏差: {stability['max_week_deviation']:.1f}w")

    # ── 保存 ──
    report = {
        "round": 29,
        "question": "Q3 risk function sensitivity",
        "description": "3风险函数 × 3窗口划分 = 9场景, 验证阶梯风险等距假设的影响",
        "scenarios": all_results,
        "stability": stability,
        "unverified_claim_addressed": "阶梯风险等距假设无临床依据",
        "claim_status": "addressed",
        "claim_note": f"9种场景下最优时点跨组最大偏差{stability['max_week_deviation']:.1f}w. "
                      f"{'分组推荐在典型风险函数下稳定.' if stability['max_week_deviation'] < 4 else '分组推荐对风险函数敏感, 需注明限制.'}",
    }

    out_path = OUT_DIR / "risk_function_sensitivity_r29.json"
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n报告: {out_path}")


if __name__ == "__main__":
    main()
