"""
Generate R78 enhanced figures:
  fig7_q1_variance_decomposition.png  — FE/RE/Residual variance breakdown
  fig8_q3_lc_bounds.png               — Manski partial ID bounds by BMI group
  fig9_q4_method_heatmap.png          — 6 methods × 3 feature sets F1 heatmap
"""
import json, warnings
from pathlib import Path

import numpy as np
import openpyxl

warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
FIG_DIR = C_DIR / "paper" / "c100_longrun" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


# ── Figure 7: Q1 Variance Decomposition ─────────────────────
def fig7_variance_decomposition():
    """Grouped bar showing FE R², conditional R², and variance composition."""
    # Data from q1_variance_decomposition_r72.json
    fe_pct = 20.3
    re_pct = 82.3
    resid_pct = 11.0
    overlap = fe_pct + re_pct + resid_pct - 100.0  # 13.6% non-orthogonal

    fe_r2 = 0.03       # LOPO-CV FE-only R²
    cond_r2 = 0.89     # conditional R²
    re_sd = 0.029
    y_mean = 0.077
    re_pct_of_mean = re_sd / y_mean * 100  # 37.6%

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))
    fig.suptitle("Q1 Y染色体浓度混合效应模型 — 方差分解", fontsize=13, fontweight="bold", y=1.02)

    # ── Left: R² comparison ──
    categories = ["固定效应\n(LOPO-CV)", "条件 R²\n(混合效应)"]
    values = [fe_r2, cond_r2]
    colors = ["#E74C3C", "#3498DB"]
    bars = ax1.bar(categories, values, color=colors, width=0.5, edgecolor="white", linewidth=1.5)
    for bar, v in zip(bars, values):
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02,
                 f"{v:.2f}", ha="center", va="bottom", fontsize=11, fontweight="bold")
    ax1.axhline(y=0, color="gray", linewidth=0.8)
    ax1.set_ylabel("R²", fontsize=11)
    ax1.set_ylim(-0.15, 1.05)
    ax1.tick_params(axis="x", labelsize=9)
    ax1.text(0.5, -0.13, "差距 = 随机效应贡献\n(个体间不可观测异质性)",
             ha="center", fontsize=8, color="gray", transform=ax1.transData)
    # Add an arrow
    ax1.annotate("", xy=(0.85, 0.89), xytext=(0.85, 0.03),
                 arrowprops=dict(arrowstyle="<->", color="green", lw=1.5))
    ax1.text(1.0, 0.46, f"RE贡献\n{cond_r2-fe_r2:.2f}", ha="left", fontsize=8, color="green")

    # ── Right: Variance composition ──
    components = ["固定效应\n(FE)", "随机效应\n(RE)", "残差\n(Residual)", "非正交\n重叠"]
    pcts = [fe_pct, re_pct, resid_pct, overlap]
    bar_colors = ["#E74C3C", "#3498DB", "#95A5A6", "#F39C12"]
    bars2 = ax2.bar(components, pcts, color=bar_colors, width=0.5, edgecolor="white", linewidth=1.5)
    for bar, v in zip(bars2, pcts):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1.0,
                 f"{v:.1f}%", ha="center", va="bottom", fontsize=10, fontweight="bold")
    ax2.axhline(y=100, color="gray", linewidth=0.8, linestyle="--", label="100% 基准")
    ax2.set_ylabel("方差占比 (%)", fontsize=11)
    ax2.set_ylim(0, 125)
    ax2.tick_params(axis="x", labelsize=9)
    ax2.legend(fontsize=8, loc="upper right")
    ax2.text(0.5, 122, f"RE SD = {re_sd:.3f} (Y均值{y_mean:.3f}的{re_pct_of_mean:.0f}%)",
             ha="center", fontsize=8, color="#3498DB", transform=ax2.transData)

    plt.tight_layout()
    path = FIG_DIR / "fig7_q1_variance_decomposition.png"
    plt.savefig(path, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"  ✓ {path.name}")


# ── Figure 8: Q3 LC Bounds ─────────────────────────────────
def fig8_lc_bounds():
    """Point-range plot of Manski partial identification bounds by BMI group."""
    # Data from left_censoring_partial_id_r73.json
    groups = ["低BMI\n[20.7, 29.0)\nn=16, LC=81%", "中BMI\n[29.0, 37.1)\nn=223, LC=87%", "高BMI\n[37.1, 46.7)\nn=21, LC=48%"]
    lowers = [10.0, 10.0, 13.1]
    uppers = [13.1, 12.7, 13.8]
    originals = [11.9, 11.3, 13.8]

    fig, ax = plt.subplots(figsize=(8, 5))
    fig.suptitle("Q3 左删失部分识别边界 (Manski Bounds) 按 BMI 组", fontsize=13, fontweight="bold")

    x = np.arange(len(groups))
    width = 0.25

    # Bounds as vertical lines with caps
    for i in range(len(groups)):
        ax.plot([i, i], [lowers[i], uppers[i]], color="gray", linewidth=3, solid_capstyle="round")
        ax.plot(i, lowers[i], "v", color="#E74C3C", markersize=10, zorder=5)
        ax.plot(i, uppers[i], "^", color="#3498DB", markersize=10, zorder=5)

    # Original estimates
    ax.scatter(x, originals, color="green", s=120, marker="D", zorder=6, label="原估计值")

    # Annotations
    offsets = [-0.15, 0, 0.15]
    for i in range(len(groups)):
        ax.annotate(f"下限={lowers[i]:.1f}w", (i, lowers[i]), textcoords="offset points",
                    xytext=(-40, -20), fontsize=8, color="#E74C3C",
                    arrowprops=dict(arrowstyle="->", color="#E74C3C", lw=0.8))
        ax.annotate(f"上限={uppers[i]:.1f}w", (i, uppers[i]), textcoords="offset points",
                    xytext=(-40, 12), fontsize=8, color="#3498DB",
                    arrowprops=dict(arrowstyle="->", color="#3498DB", lw=0.8))

    # Extreme scenarios annotations
    ax.annotate("极端假设: 高BMI组\nLC全部取10w → 13.1w",
                xy=(2, 13.1), xytext=(2.5, 12.5), fontsize=7.5, color="gray",
                arrowprops=dict(arrowstyle="->", color="gray", lw=0.8))
    ax.annotate("低BMI组n=16\n边界极宽\n[10.0, 13.1]",
                xy=(0, 11.5), xytext=(-0.3, 9.0), fontsize=7.5, color="#E74C3C",
                arrowprops=dict(arrowstyle="->", color="#E74C3C", lw=0.8))

    ax.set_xticks(x)
    ax.set_xticklabels(groups, fontsize=9)
    ax.set_ylabel("中位达标时间 (周)", fontsize=11)
    ax.set_ylim(8, 16)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    path = FIG_DIR / "fig8_q3_lc_bounds.png"
    plt.savefig(path, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"  ✓ {path.name}")


# ── Figure 9: Q4 Method Comparison Heatmap ────────────────
def fig9_method_heatmap():
    """Heatmap of 6 methods × 3 feature sets, F1 scores."""
    # Data from q4_anomaly_comparison_r74.json
    # Recompute from that JSON
    r74_path = OUT_DIR / "q4_anomaly_comparison_r74.json"
    with open(r74_path) as f:
        data = json.load(f)

    # Extract F1 scores for method × feature_set combinations
    methods = ["Xconc_threshold", "OneClassSVM", "IsolationForest", "LOF", "EllipticEnvelope", "HBOS"]
    feature_sets = ["Z_scores", "Z+Xconc", "Full"]
    display_methods = ["Xconc阈值", "OneClassSVM", "IsolationForest", "LOF", "EllipticEnvelope", "HBOS"]
    display_features = ["仅Z分数", "Z+X浓度", "全特征(9维)"]

    f1_matrix = np.full((len(methods), len(feature_sets)), np.nan)
    sens_matrix = np.full((len(methods), len(feature_sets)), np.nan)
    spec_matrix = np.full((len(methods), len(feature_sets)), np.nan)

    for i, m in enumerate(methods):
        for j, fs in enumerate(feature_sets):
            key = f"{m}_{fs}" if m != "Xconc_threshold" else "Xconc_threshold"
            if key in data.get("results", {}):
                f1_matrix[i, j] = data["results"][key]["f1"]
                sens_matrix[i, j] = data["results"][key]["sens"]
                spec_matrix[i, j] = data["results"][key]["spec"]
            if m == "Xconc_threshold" and j > 0:
                # Xconc threshold is feature-set independent, same value for all
                f1_matrix[i, j] = f1_matrix[i, 0] if not np.isnan(f1_matrix[i, 0]) else np.nan
                sens_matrix[i, j] = sens_matrix[i, 0] if not np.isnan(sens_matrix[i, 0]) else np.nan
                spec_matrix[i, j] = spec_matrix[i, 0] if not np.isnan(spec_matrix[i, 0]) else np.nan

    # Also try without "Full" for methods that don't have it
    # Map the actual keys
    results = data.get("results", {})
    for i, m in enumerate(methods):
        for j, fs in enumerate(feature_sets):
            rs_key = f"{m}_{fs}"
            if m == "Xconc_threshold":
                rs_key = "Xconc_threshold"
            if rs_key in results:
                f1_matrix[i, j] = results[rs_key]["f1"]

    fig, ax = plt.subplots(figsize=(8, 5.5))
    fig.suptitle("Q4 异常检测方法比较 — F1 分数热力图", fontsize=13, fontweight="bold")

    # Mask NaN
    mask = np.isnan(f1_matrix)
    cmap = plt.cm.YlOrRd
    cmap.set_bad("lightgray")

    im = ax.imshow(f1_matrix, cmap=cmap, aspect="auto", vmin=0, vmax=0.6)

    # Text annotations
    for i in range(len(methods)):
        for j in range(len(feature_sets)):
            val = f1_matrix[i, j]
            if not np.isnan(val):
                text_color = "white" if val > 0.35 else "black"
                ax.text(j, i, f"F1={val:.3f}\nSens={sens_matrix[i,j]:.2f}\nSpec={spec_matrix[i,j]:.2f}",
                        ha="center", va="center", fontsize=7.5, color=text_color,
                        fontweight="bold" if val == np.nanmax(f1_matrix) else "normal")

    # Highlight best in each column
    for j in range(len(feature_sets)):
        col = f1_matrix[:, j]
        if not np.all(np.isnan(col)):
            best_idx = np.nanargmax(col)
            ax.text(j, best_idx, f"  ★ BEST", ha="left", va="center", fontsize=8,
                    color="green", fontweight="bold")

    ax.set_xticks(range(len(feature_sets)))
    ax.set_yticks(range(len(methods)))
    ax.set_xticklabels(display_features, fontsize=10)
    ax.set_yticklabels(display_methods, fontsize=10)
    ax.set_xlabel("特征集", fontsize=11)
    ax.set_ylabel("检测方法", fontsize=11)

    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("F1 分数", fontsize=10)

    plt.tight_layout()
    path = FIG_DIR / "fig9_q4_method_heatmap.png"
    plt.savefig(path, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"  ✓ {path.name}")


# ── Main ──────────────────────────────────────────────────
def main():
    print("\n" + "=" * 60)
    print("R78 图表增强")
    print("=" * 60)

    print("\n【Fig 7】Q1 方差分解")
    fig7_variance_decomposition()

    print("\n【Fig 8】Q3 LC 边界图")
    fig8_lc_bounds()

    print("\n【Fig 9】Q4 方法比较热力图")
    fig9_method_heatmap()

    print("\n" + "=" * 60)
    print("3 张图表已生成到:", FIG_DIR)
    print("=" * 60)


if __name__ == "__main__":
    main()
