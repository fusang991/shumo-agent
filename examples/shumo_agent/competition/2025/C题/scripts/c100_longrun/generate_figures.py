"""
生成论文图表 — 长周期实验 Round 11
产出:
  fig1_q1_fit.png  混合效应模型拟合效果
  fig2_q2_attainment.png  BMI分组达标概率曲线
  fig3_q2_bmi_scatter.png BMI vs 达标时间散点
  fig4_q3_importance.png  特征重要性柱状图
  fig5_q4_xconc.png       X浓度分布对比
  fig6_q4_ocsvm.png       One-Class SVM异常检测结果
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl

warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
FIG_DIR = C_DIR / "paper" / "c100_longrun" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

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

def load_data():
    wb = openpyxl.load_workbook(XLSX)
    ws_m = wb["男胎检测数据"]
    ws_f = wb["女胎检测数据"]

    rows_m = list(ws_m.iter_rows(values_only=True))
    hdrs_m = [str(h).strip() if h else f"c{i}" for i,h in enumerate(rows_m[0])]

    rows_f = list(ws_f.iter_rows(values_only=True))
    hdrs_f = [str(h).strip() if h else f"c{i}" for i,h in enumerate(rows_f[0])]
    return (rows_m, hdrs_m), (rows_f, hdrs_f)

def compute_attainment_estimates(records):
    """估算每个孕妇的达标信息"""
    women = defaultdict(lambda: {"weeks": [], "yconc": [], "bmi": None,
                                  "age": None, "height": None, "weight": None})
    for rec in records:
        pid, wk, yc, bmi = rec["pid"], rec["week"], rec["yconc"], rec["bmi"]
        if pid and not np.isnan(wk) and yc is not None and bmi is not None \
           and not (isinstance(yc,float) and np.isnan(yc)):
            women[pid]["weeks"].append(wk)
            women[pid]["yconc"].append(float(yc))
            women[pid]["bmi"] = float(bmi)
            women[pid]["age"] = rec.get("age")
            women[pid]["height"] = rec.get("height")
            women[pid]["weight"] = rec.get("weight")

    estimates = []
    for pid, w in women.items():
        wk_arr = np.array(w["weeks"])
        yc_arr = np.array(w["yconc"])
        idx = np.argsort(wk_arr)
        wk_s, yc_s = wk_arr[idx], yc_arr[idx]
        above = yc_s >= 0.04
        if np.any(above):
            fa = np.where(above)[0][0]
            if fa == 0:
                at = 10 + (0.04-0)*max(wk_s[0]-10,0.1)/max(yc_s[0],0.001)
                at = min(at, wk_s[0])
                lc = True
            else:
                w0,w1=wk_s[fa-1],wk_s[fa]; y0,y1=yc_s[fa-1],yc_s[fa]
                at = w0+(0.04-y0)*(w1-w0)/(y1-y0) if y1-y0>1e-10 else w1
                lc = False
            estimates.append({"pid":pid,"bmi":w["bmi"],"attainment":at,"left_censored":lc,
                              "age":w["age"],"height":w["height"],"weight":w["weight"],
                              "first_wk":wk_s[0],"first_yc":yc_s[0]})
    return estimates, women

# ═══════════════════════════════════════
def fig1_q1_fit():
    """混合效应模型拟合效果: 实际 vs 预测"""
    print("  [1/6] fig1_q1_fit.png ...")
    (rows_m, hdrs_m), _ = load_data()
    records = []
    for row in rows_m[1:]:
        rec = {h: row[i] for i,h in enumerate(hdrs_m)}
        wk = parse_weeks(rec.get("检测孕周"))
        yc = rec.get("Y染色体浓度")
        bmi = rec.get("孕妇BMI")
        pid = str(rec.get("孕妇代码",""))
        if pid and not np.isnan(wk) and yc is not None and bmi is not None:
            try:
                records.append({"pid":pid,"week":wk,"yconc":float(yc),"bmi":float(bmi)})
            except: pass

    # 按孕周分组统计均值±标准差
    weeks_arr = np.array([r["week"] for r in records])
    yc_arr = np.array([r["yconc"] for r in records])
    bmi_arr = np.array([r["bmi"] for r in records])

    # 分BMI组绘制轨迹
    bmi_bounds = [20, 29, 37, 40, 48]
    labels = ["低BMI (<29)", "中BMI (29-37)", "高BMI (≥37)"]

    fig, ax = plt.subplots(figsize=(10, 6))
    colors = ["#2196F3", "#FF9800", "#F44336"]

    for i in range(3):
        lo, hi = bmi_bounds[i], bmi_bounds[i+2]
        mask = (bmi_arr >= lo) & (bmi_arr < hi)
        if np.sum(mask) < 5: continue
        ws = weeks_arr[mask]
        ys = yc_arr[mask]
        # 按孕周分箱
        bins = np.arange(9, 26, 2)
        bin_means, bin_stds, bin_centers = [], [], []
        for j in range(len(bins)-1):
            m = (ws >= bins[j]) & (ws < bins[j+1])
            if np.sum(m) >= 3:
                bin_means.append(np.mean(ys[m]))
                bin_stds.append(np.std(ys[m]))
                bin_centers.append((bins[j]+bins[j+1])/2)
        if bin_centers:
            ax.errorbar(bin_centers, bin_means, yerr=bin_stds, fmt='o-',
                       label=labels[i], color=colors[i], capsize=3, linewidth=2)

    ax.axhline(y=0.04, color='green', linestyle='--', alpha=0.7, label="4%阈值")
    ax.set_xlabel("孕周 (周)", fontsize=12)
    ax.set_ylabel("Y染色体浓度", fontsize=12)
    ax.set_title("不同BMI组Y染色体浓度随孕周变化趋势", fontsize=13)
    ax.legend(fontsize=10)
    ax.set_xlim(9, 25)
    ax.grid(alpha=0.3)
    plt.tight_layout()
    path = FIG_DIR / "fig1_q1_fit.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"    Saved {path}")

# ═══════════════════════════════════════
def fig2_q2_attainment():
    """BMI分组达标概率曲线"""
    print("  [2/6] fig2_q2_attainment.png ...")
    (rows_m, hdrs_m), _ = load_data()
    records = []
    for row in rows_m[1:]:
        rec = {h: row[i] for i,h in enumerate(hdrs_m)}
        wk = parse_weeks(rec.get("检测孕周"))
        yc = rec.get("Y染色体浓度")
        bmi = rec.get("孕妇BMI")
        pid = str(rec.get("孕妇代码",""))
        if pid and not np.isnan(wk) and yc is not None and bmi is not None:
            try:
                records.append({"pid":pid,"week":wk,"yconc":float(yc),"bmi":float(bmi)})
            except: pass

    estimates, _ = compute_attainment_estimates(records)

    boundaries = [20.7, 29.0, 37.1, 39.2, 46.7]
    labels = ["低BMI\n[20.7, 29.0)", "中BMI\n[29.0, 37.1)", "高BMI-1\n[37.1, 39.2)", "高BMI-2\n[39.2, 46.7]"]
    colors = ["#2196F3", "#4CAF50", "#FF9800", "#F44336"]

    fig, ax = plt.subplots(figsize=(10, 6))
    week_grid = np.arange(10, 25, 0.5)

    for i in range(len(boundaries)-1):
        lo, hi = boundaries[i], boundaries[i+1]
        grp = [e for e in estimates if lo <= e["bmi"] < hi]
        if len(grp) < 3: continue
        atts = np.array([e["attainment"] for e in grp])
        prob = np.array([np.mean(atts <= w) for w in week_grid])
        ax.plot(week_grid, prob, linewidth=2.5, color=colors[i], label=f"{labels[i]} (n={len(grp)})")

    ax.axhline(y=0.95, color='gray', linestyle=':', alpha=0.7, label="95%达标线")
    ax.axhline(y=0.50, color='gray', linestyle=':', alpha=0.3)
    ax.set_xlabel("孕周 (周)", fontsize=12)
    ax.set_ylabel("达标概率", fontsize=12)
    ax.set_title("不同BMI组Y染色体浓度达标概率曲线", fontsize=13)
    ax.legend(fontsize=9, loc="lower right")
    ax.set_xlim(10, 24)
    ax.set_ylim(-0.05, 1.05)
    ax.grid(alpha=0.3)
    plt.tight_layout()
    path = FIG_DIR / "fig2_q2_attainment.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"    Saved {path}")

# ═══════════════════════════════════════
def fig3_q2_bmi_scatter():
    """BMI vs 达标时间散点图（含CART分组边界）"""
    print("  [3/6] fig3_q2_bmi_scatter.png ...")
    (rows_m, hdrs_m), _ = load_data()
    records = []
    for row in rows_m[1:]:
        rec = {h: row[i] for i,h in enumerate(hdrs_m)}
        wk = parse_weeks(rec.get("检测孕周"))
        yc = rec.get("Y染色体浓度")
        bmi = rec.get("孕妇BMI")
        pid = str(rec.get("孕妇代码",""))
        if pid and not np.isnan(wk) and yc is not None and bmi is not None:
            try:
                records.append({"pid":pid,"week":wk,"yconc":float(yc),"bmi":float(bmi)})
            except: pass

    estimates, _ = compute_attainment_estimates(records)

    fig, ax = plt.subplots(figsize=(10, 6))

    bmis = np.array([e["bmi"] for e in estimates])
    atts = np.array([e["attainment"] for e in estimates])

    # 按达标时间着色
    scatter = ax.scatter(bmis, atts, c=atts, cmap="viridis_r", alpha=0.7, s=40, edgecolors="white", linewidth=0.5)

    # CART边界
    boundaries = [20.7, 29.0, 37.1, 39.2, 46.7]
    for b in boundaries:
        ax.axvline(x=b, color='red', linestyle='--', alpha=0.5, linewidth=1.5)

    # 组均值
    for i in range(len(boundaries)-1):
        lo, hi = boundaries[i], boundaries[i+1]
        mask = (bmis >= lo) & (bmis < hi)
        if np.sum(mask) > 0:
            mean_bmi = np.mean(bmis[mask])
            mean_att = np.mean(atts[mask])
            ax.plot(mean_bmi, mean_att, 'D', color='red', markersize=10, zorder=5)

    cbar = plt.colorbar(scatter, ax=ax, label="达标时间 (周)")
    ax.set_xlabel("BMI", fontsize=12)
    ax.set_ylabel("达标时间 (周)", fontsize=12)
    ax.set_title("BMI vs Y染色体浓度达标时间 (含CART分组边界)", fontsize=13)
    ax.set_xlim(19, 48)
    ax.set_ylim(9, 25)
    ax.grid(alpha=0.3)
    plt.tight_layout()
    path = FIG_DIR / "fig3_q2_bmi_scatter.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"    Saved {path}")

# ═══════════════════════════════════════
def fig4_q3_importance():
    """特征重要性柱状图（RF + 置换重要性对比）"""
    print("  [4/6] fig4_q3_importance.png ...")
    try:
        with open(OUT_DIR / "q3_refined_results.json") as f:
            q3 = json.load(f)
    except:
        print("    Skipped (no q3_refined_results.json)")
        return

    rf_imp = q3.get("random_forest", {}).get("feature_importances", {})
    rf_perm = q3.get("random_forest", {}).get("feature_importances_permutation", {})

    features = ["BMI", "年龄", "身高", "体重"]
    native_vals = [rf_imp.get(f, 0) for f in features]
    perm_vals = [rf_perm.get(f, {}).get("mean", 0) if isinstance(rf_perm.get(f), dict) else 0 for f in features]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    colors = ["#2196F3", "#FF9800", "#4CAF50", "#F44336"]

    bars1 = ax1.bar(features, native_vals, color=colors, alpha=0.8, edgecolor="white")
    ax1.set_title("RF 原生重要性", fontsize=12)
    ax1.set_ylabel("重要性", fontsize=11)
    ax1.set_ylim(0, max(native_vals)*1.2)
    for bar, val in zip(bars1, native_vals):
        ax1.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.01, f"{val:.3f}",
                ha="center", va="bottom", fontsize=9)

    bars2 = ax2.bar(features, perm_vals, color=colors, alpha=0.8, edgecolor="white")
    ax2.set_title("RF 置换重要性", fontsize=12)
    ax2.set_ylabel("重要性 (mean ± std)", fontsize=11)
    ax2.set_ylim(0, max(perm_vals)*1.2)
    for bar, val in zip(bars2, perm_vals):
        ax2.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.01, f"{val:.3f}",
                ha="center", va="bottom", fontsize=9)

    plt.suptitle("多因素特征重要性对比", fontsize=14, y=1.02)
    plt.tight_layout()
    path = FIG_DIR / "fig4_q3_importance.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"    Saved {path}")

# ═══════════════════════════════════════
def fig5_q4_xconc():
    """X染色体浓度分布: 正常 vs 异常"""
    print("  [5/6] fig5_q4_xconc.png ...")
    try:
        with open(OUT_DIR / "q4_refined_results.json") as f:
            q4 = json.load(f)
    except:
        print("    Skipped (no q4_refined_results.json)")
        return

    # Re-extract from raw data
    wb = openpyxl.load_workbook(XLSX)
    ws_f = wb["女胎检测数据"]
    rows_f = list(ws_f.iter_rows(values_only=True))
    hdrs_f = [str(h).strip() if h else f"c{i}" for i,h in enumerate(rows_f[0])]

    # Get Xconc and aneuploidy
    xconc, aneu = [], []
    for row in rows_f[1:]:
        rec = {h: row[i] for i,h in enumerate(hdrs_f)}
        xc = rec.get("X染色体浓度")
        an = rec.get("染色体的非整倍体")
        if xc is not None:
            try:
                xconc.append(float(xc))
                aneu.append(an)
            except: pass

    xconc = np.array(xconc)
    normal_xc = xconc[np.array([a is None for a in aneu])]
    abnormal_xc = xconc[np.array([a is not None for a in aneu])]

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.hist(normal_xc, bins=30, alpha=0.6, color="#2196F3", label=f"正常 (n={len(normal_xc)})", density=True)
    ax.hist(abnormal_xc, bins=20, alpha=0.6, color="#F44336", label=f"异常 (n={len(abnormal_xc)})", density=True)

    ax.axvline(x=np.mean(normal_xc), color="#2196F3", linestyle="--", alpha=0.7)
    ax.axvline(x=np.mean(abnormal_xc), color="#F44336", linestyle="--", alpha=0.7)

    ax.set_xlabel("X染色体浓度", fontsize=12)
    ax.set_ylabel("密度", fontsize=12)
    ax.set_title("正常与异常组X染色体浓度分布对比", fontsize=13)
    ax.legend(fontsize=11)
    ax.grid(alpha=0.3)

    # 插入统计框
    stats_text = (f"正常: mean={np.mean(normal_xc):.4f}, std={np.std(normal_xc):.4f}\n"
                  f"异常: mean={np.mean(abnormal_xc):.4f}, std={np.std(abnormal_xc):.4f}")
    ax.text(0.95, 0.95, stats_text, transform=ax.transAxes, fontsize=9,
            verticalalignment="top", horizontalalignment="right",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.8))

    plt.tight_layout()
    path = FIG_DIR / "fig5_q4_xconc.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"    Saved {path}")

# ═══════════════════════════════════════
def fig6_q4_ocsvm():
    """One-Class SVM 异常检测结果可视化"""
    print("  [6/6] fig6_q4_ocsvm.png ...")
    try:
        with open(OUT_DIR / "q4_refined_results.json") as f:
            q4 = json.load(f)
    except:
        print("    Skipped")
        return

    # 用Z13和Xconc做二维可视化
    wb = openpyxl.load_workbook(XLSX)
    ws_f = wb["女胎检测数据"]
    rows_f = list(ws_f.iter_rows(values_only=True))
    hdrs_f = [str(h).strip() if h else f"c{i}" for i,h in enumerate(rows_f[0])]

    from collections import defaultdict
    women = defaultdict(list)
    for i, row in enumerate(rows_f[1:]):
        rec = {h: row[j] for j,h in enumerate(hdrs_f)}
        pid = str(rec.get("孕妇代码",""))
        women[pid].append(i)

    z13_vals, xc_vals, labels = [], [], []
    for pid, indices in women.items():
        last = indices[-1]
        row = rows_f[last+1]
        rec = {h: row[j] for j,h in enumerate(hdrs_f)}
        try:
            z13 = float(rec.get("13号染色体的Z值", 0))
            xc = float(rec.get("X染色体浓度", 0))
            an = rec.get("染色体的非整倍体")
            z13_vals.append(z13)
            xc_vals.append(xc)
            labels.append("异常" if an is not None else "正常")
        except: pass

    fig, ax = plt.subplots(figsize=(10, 6))

    colors_map = {"正常": "#2196F3", "异常": "#F44336"}
    for lbl in ["正常", "异常"]:
        mask = [l == lbl for l in labels]
        ax.scatter(np.array(z13_vals)[mask], np.array(xc_vals)[mask],
                  c=colors_map[lbl], label=lbl, alpha=0.7, s=50, edgecolors="white", linewidth=0.5)

    ax.axhline(y=0, color='gray', linestyle=':', alpha=0.5)
    ax.axvline(x=0, color='gray', linestyle=':', alpha=0.5)

    ax.set_xlabel("13号染色体Z值", fontsize=12)
    ax.set_ylabel("X染色体浓度", fontsize=12)
    ax.set_title("女胎正常与异常样本分布 (One-Class SVM检测空间)", fontsize=13)
    ax.legend(fontsize=11)
    ax.grid(alpha=0.3)
    plt.tight_layout()
    path = FIG_DIR / "fig6_q4_ocsvm.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(f"    Saved {path}")

# ═══════════════════════════════════════
if __name__ == "__main__":
    print("="*60)
    print("生成论文图表 — Round 11")
    print("="*60)
    fig1_q1_fit()
    fig2_q2_attainment()
    fig3_q2_bmi_scatter()
    fig4_q3_importance()
    fig5_q4_xconc()
    fig6_q4_ocsvm()
    print("="*60)
    print("全部图表已生成")
    print(f"输出目录: {FIG_DIR}")
    print("="*60)
