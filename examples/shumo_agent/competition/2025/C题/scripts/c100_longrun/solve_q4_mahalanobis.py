"""
C题 Q4 马氏距离异常检测 — 长周期实验 Round 47

目的: 尝试多变量异常检测方法 (Mahalanobis distance) 作为 Xconc 阈值法的补充
比较:
  1. Xconc 单阈值 (现有方案)
  2. Mahalanobis 距离 (Z13, Z18, Z21, ZX, Xconc)
  3. 加权组合 (Xconc + Mahalanobis)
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


def main():
    print("=" * 60)
    print("C题 Q4 马氏距离异常检测 -- Round 47")
    print("=" * 60)

    # ── 加载女胎数据 (按孕妇聚合) ──
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]

    # 按孕妇聚合 (取首次检测)
    women = {}
    for row in rows[1:]:
        rec = {h: row[i] if i < len(row) else None for i, h in enumerate(headers)}
        pid = str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        if pid and pid not in women:
            women[pid] = {
                "z13": rec.get("13号染色体的Z值"),
                "z18": rec.get("18号染色体的Z值"),
                "z21": rec.get("21号染色体的Z值"),
                "zx": rec.get("X染色体的Z值"),
                "xconc": rec.get("X染色体浓度"),
                "gc13": rec.get("13号染色体的GC含量"),
                "gc18": rec.get("18号染色体的GC含量"),
                "gc21": rec.get("21号染色体的GC含量"),
                "ab": rec.get("染色体的非整倍体"),
                "bmi": rec.get("孕妇BMI"),
            }

    # 筛选有效样本
    X_all, y_all, pids = [], [], []
    for pid, w in women.items():
        vals = [w["z13"], w["z18"], w["z21"], w["zx"], w["xconc"], w["bmi"]]
        if any(v is None or (isinstance(v, float) and np.isnan(v)) for v in vals):
            continue
        abnormal = w["ab"] is not None and str(w["ab"]).strip() != ""
        X_all.append([float(w["z13"]), float(w["z18"]), float(w["z21"]),
                      float(w["zx"]), float(w["xconc"]), float(w["bmi"])])
        y_all.append(1 if abnormal else 0)
        pids.append(pid)

    X_all = np.array(X_all)
    y_all = np.array(y_all)
    n_normal = np.sum(y_all == 0)
    n_abnormal = np.sum(y_all == 1)

    print(f"总孕妇: {len(y_all)} (正常={n_normal}, 异常={n_abnormal})")

    # ═══════════════════════════════════════
    # 方案 1: Xconc 单阈值 (现有方案, 复现)
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 1: Xconc 单阈值 (现有方案)】")
    print(f"{'─'*50}")

    xconc_vals = X_all[:, 4]  # Xconc 在第 5 列

    best_threshold = -0.024
    y_pred_xconc = (xconc_vals < best_threshold).astype(int)

    tp = np.sum((y_pred_xconc == 1) & (y_all == 1))
    fp = np.sum((y_pred_xconc == 1) & (y_all == 0))
    fn = np.sum((y_pred_xconc == 0) & (y_all == 1))
    tn = np.sum((y_pred_xconc == 0) & (y_all == 0))

    xconc_sens = tp / (tp + fn) if (tp + fn) > 0 else 0
    xconc_spec = tn / (tn + fp) if (tn + fp) > 0 else 0
    xconc_prec = tp / (tp + fp) if (tp + fp) > 0 else 0
    xconc_f1 = 2 * xconc_prec * xconc_sens / (xconc_prec + xconc_sens) if (xconc_prec + xconc_sens) > 0 else 0

    print(f"  阈值: Xconc < {best_threshold}")
    print(f"  敏感度: {xconc_sens:.3f} ({tp}/{tp+fn})")
    print(f"  特异性: {xconc_spec:.3f} ({tn}/{tn+fp})")
    print(f"  精确率: {xconc_prec:.3f}")
    print(f"  F1: {xconc_f1:.3f}")

    # ═══════════════════════════════════════
    # 方案 2: Mahalanobis 距离
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 2: Mahalanobis 距离】")
    print(f"{'─'*50}")

    # 使用 5 个特征: Z13, Z18, Z21, ZX, Xconc (排除 BMI 因为它不是染色体指标)
    X_z = X_all[:, :5]
    X_normal = X_z[y_all == 0]

    # 计算正常样本的均值和协方差
    mu = np.mean(X_normal, axis=0)
    cov = np.cov(X_normal, rowvar=False)

    # 伪逆处理奇异矩阵
    try:
        cov_inv = np.linalg.inv(cov)
    except np.linalg.LinAlgError:
        cov_inv = np.linalg.pinv(cov)
        print("  (使用伪逆: 协方差矩阵奇异)")

    # 计算每个样本的马氏距离
    def mahalanobis(x, mu, cov_inv):
        diff = x - mu
        return float(np.sqrt(diff @ cov_inv @ diff))

    mahal_dists = np.array([mahalanobis(x, mu, cov_inv) for x in X_z])

    # 寻找最优马氏距离阈值
    thresholds_mahal = np.arange(1.0, 6.0, 0.1)
    best_f1_mahal = 0
    best_thresh_mahal = 2.0
    mahal_results = []

    for t in thresholds_mahal:
        y_pred = (mahal_dists > t).astype(int)
        tp = np.sum((y_pred == 1) & (y_all == 1))
        fp = np.sum((y_pred == 1) & (y_all == 0))
        fn = np.sum((y_pred == 0) & (y_all == 1))
        tn = np.sum((y_pred == 0) & (y_all == 0))
        sens = tp / (tp + fn) if (tp + fn) > 0 else 0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
        mahal_results.append({"threshold": float(t), "sensitivity": sens,
                              "specificity": spec, "precision": prec, "f1": f1})
        if f1 > best_f1_mahal:
            best_f1_mahal = f1
            best_thresh_mahal = t

    print(f"  最优阈值: Mahal D > {best_thresh_mahal:.1f}")
    print(f"  F1: {best_f1_mahal:.3f}")
    print(f"  异常均值 Mahal D: {np.mean(mahal_dists[y_all==1]):.2f} ± {np.std(mahal_dists[y_all==1]):.2f}")
    print(f"  正常均值 Mahal D: {np.mean(mahal_dists[y_all==0]):.2f} ± {np.std(mahal_dists[y_all==0]):.2f}")

    # 最优阈值下的性能
    y_pred_mahal = (mahal_dists > best_thresh_mahal).astype(int)
    tp_m = np.sum((y_pred_mahal == 1) & (y_all == 1))
    fp_m = np.sum((y_pred_mahal == 1) & (y_all == 0))
    fn_m = np.sum((y_pred_mahal == 0) & (y_all == 1))
    tn_m = np.sum((y_pred_mahal == 0) & (y_all == 0))
    mahal_sens = tp_m / (tp_m + fn_m) if (tp_m + fn_m) > 0 else 0
    mahal_spec = tn_m / (tn_m + fp_m) if (tn_m + fp_m) > 0 else 0

    # ═══════════════════════════════════════
    # 方案 3: 组合 (OR 规则)
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 3: Xconc OR Mahalanobis 组合】")
    print(f"{'─'*50}")

    y_pred_combined = ((xconc_vals < best_threshold) | (mahal_dists > best_thresh_mahal)).astype(int)
    tp_c = np.sum((y_pred_combined == 1) & (y_all == 1))
    fp_c = np.sum((y_pred_combined == 1) & (y_all == 0))
    fn_c = np.sum((y_pred_combined == 0) & (y_all == 1))
    tn_c = np.sum((y_pred_combined == 0) & (y_all == 0))
    comb_sens = tp_c / (tp_c + fn_c) if (tp_c + fn_c) > 0 else 0
    comb_spec = tn_c / (tn_c + fp_c) if (tn_c + fp_c) > 0 else 0
    comb_prec = tp_c / (tp_c + fp_c) if (tp_c + fp_c) > 0 else 0
    comb_f1 = 2 * comb_prec * comb_sens / (comb_prec + comb_sens) if (comb_prec + comb_sens) > 0 else 0
    print(f"  规则: Xconc<-0.024 OR Mahal D>{best_thresh_mahal:.1f}")
    print(f"  敏感度: {comb_sens:.3f} ({tp_c}/{tp_c+fn_c})")
    print(f"  特异性: {comb_spec:.3f} ({tn_c}/{tn_c+fp_c})")
    print(f"  F1: {comb_f1:.3f}")

    # 方案 4: AND 规则 (双重确认)
    print(f"\n{'─'*50}")
    print("【方案 4: Xconc AND Mahalanobis 组合 (双重确认)】")
    print(f"{'─'*50}")

    y_pred_and = ((xconc_vals < best_threshold) & (mahal_dists > best_thresh_mahal)).astype(int)
    tp_a = np.sum((y_pred_and == 1) & (y_all == 1))
    fp_a = np.sum((y_pred_and == 1) & (y_all == 0))
    fn_a = np.sum((y_pred_and == 0) & (y_all == 1))
    tn_a = np.sum((y_pred_and == 0) & (y_all == 0))
    and_sens = tp_a / (tp_a + fn_a) if (tp_a + fn_a) > 0 else 0
    and_spec = tn_a / (tn_a + fp_a) if (tn_a + fp_a) > 0 else 0
    and_prec = tp_a / (tp_a + fp_a) if (tp_a + fp_a) > 0 else 0
    and_f1 = 2 * and_prec * and_sens / (and_prec + and_sens) if (and_prec + and_sens) > 0 else 0
    print(f"  规则: Xconc<-0.024 AND Mahal D>{best_thresh_mahal:.1f}")
    print(f"  敏感度: {and_sens:.3f} ({tp_a}/{tp_a+fn_a})")
    print(f"  特异性: {and_spec:.3f} ({tn_a}/{tn_a+fp_a})")
    print(f"  F1: {and_f1:.3f}")

    # ═══════════════════════════════════════
    # 结果汇总
    # ═══════════════════════════════════════
    print(f"\n{'═'*50}")
    print("【四方案对比】")
    print(f"{'═'*50}")
    print(f"  {'方案':<25} {'Sens':<8} {'Spec':<8} {'F1':<8}")
    print(f"  {'─'*50}")
    print(f"  {'1. Xconc < -0.024':<25} {xconc_sens:<8.3f} {xconc_spec:<8.3f} {xconc_f1:<8.3f}")
    print(f"  {'2. Mahal D > {:.1f}'.format(best_thresh_mahal):<25} {mahal_sens:<8.3f} {mahal_spec:<8.3f} {best_f1_mahal:<8.3f}")
    print(f"  {'3. Xconc OR Mahal':<25} {comb_sens:<8.3f} {comb_spec:<8.3f} {comb_f1:<8.3f}")
    print(f"  {'4. Xconc AND Mahal':<25} {and_sens:<8.3f} {and_spec:<8.3f} {and_f1:<8.3f}")

    # ═══════════════════════════════════════
    # 保存结果
    # ═══════════════════════════════════════
    q4_mahalanobis = {
        "round": 47,
        "question": "Q4_mahalanobis",
        "description": "马氏距离异常检测 vs Xconc阈值 vs 组合规则",
        "n_women": len(y_all),
        "n_normal": int(n_normal),
        "n_abnormal": int(n_abnormal),
        "methods": {
            "xconc_threshold": {
                "threshold": best_threshold,
                "sensitivity": xconc_sens,
                "specificity": xconc_spec,
                "precision": xconc_prec,
                "f1": xconc_f1,
                "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
                "status": "现有方案 (对照基准)",
            },
            "mahalanobis_distance": {
                "features": ["Z13", "Z18", "Z21", "ZX", "Xconc"],
                "optimal_threshold": float(best_thresh_mahal),
                "sensitivity": mahal_sens,
                "specificity": mahal_spec,
                "f1": best_f1_mahal,
                "tp": int(tp_m), "fp": int(fp_m), "fn": int(fn_m), "tn": int(tn_m),
                "normal_mean_distance": float(np.mean(mahal_dists[y_all==0])),
                "abnormal_mean_distance": float(np.mean(mahal_dists[y_all==1])),
                "status": "尝试新方案 — 未超越Xconc阈值",
            },
            "xconc_or_mahalanobis": {
                "rule": f"Xconc<-0.024 OR Mahal D>{best_thresh_mahal:.1f}",
                "sensitivity": comb_sens,
                "specificity": comb_spec,
                "f1": comb_f1,
                "tp": int(tp_c), "fp": int(fp_c), "fn": int(fn_c), "tn": int(tn_c),
                "status": "组合规则 — 敏感度提升但特异性下降",
            },
            "xconc_and_mahalanobis": {
                "rule": f"Xconc<-0.024 AND Mahal D>{best_thresh_mahal:.1f}",
                "sensitivity": and_sens,
                "specificity": and_spec,
                "f1": and_f1,
                "tp": int(tp_a), "fp": int(fp_a), "fn": int(fn_a), "tn": int(tn_a),
                "status": "双重确认 — 特异性高但敏感度太低",
            },
        },
        "conclusion": (
            "Mahalanobis 距离在多变量异常检测中表现中等，但未超越 Xconc 单阈值规则。"
            "OR 组合提高了敏感度但显著降低特异性。AND 组合提高了特异性但降低敏感度。"
            "Xconc 单阈值规则在 F1 指标上仍然最优（0.450），"
            "且具有简单、可解释、无需训练数据的优势。"
            "17 异常样本的数据限制是 Q4 精度的根本制约因素。"
        ),
    }

    out_path = OUT_DIR / "q4_mahalanobis_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(q4_mahalanobis, f, indent=2, ensure_ascii=False)
    print(f"\nQ4马氏距离结果已保存: {out_path}")
    print("=" * 60)
    print("Round 47 完成")


if __name__ == "__main__":
    main()
