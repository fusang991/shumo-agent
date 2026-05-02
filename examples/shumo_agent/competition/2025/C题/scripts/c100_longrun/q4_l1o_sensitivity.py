"""
Q4 留一异常 (L1O) 敏感性分析 — Round 84

依次移除每个异常样本，重新计算 Xconc 阈值和 EllipticEnvelope 的 F1，
评估结论对单个异常的敏感性。
"""
import json, warnings
from pathlib import Path
from collections import OrderedDict

import numpy as np
import openpyxl
from sklearn.covariance import EllipticEnvelope

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_female_data():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    women = OrderedDict()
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
    return list(women.items())


def extract_xy(women_data, feature_names):
    X, y, pids = [], [], []
    for pid, w in women_data:
        feat = []
        valid = True
        for fn in feature_names:
            val = w.get(fn)
            if val is None or (isinstance(val, float) and np.isnan(val)):
                valid = False
                break
            feat.append(float(val))
        if not valid:
            continue
        label = 0 if (w.get("ab") is None or str(w.get("ab", "")).strip() == "") else 1
        X.append(feat)
        y.append(label)
        pids.append(pid)
    return np.array(X), np.array(y), pids


def evaluate_xconc_fixed(X, y, xconc_idx, threshold=-0.024):
    """使用固定阈值评估 Xconc 规则"""
    pred = (X[:, xconc_idx] < threshold).astype(int)
    tp = int(np.sum((pred == 1) & (y == 1)))
    fp = int(np.sum((pred == 1) & (y == 0)))
    fn = int(np.sum((pred == 0) & (y == 1)))
    tn = int(np.sum((pred == 0) & (y == 0)))
    sens = tp / (tp + fn) if (tp + fn) > 0 else 0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0
    f1 = 2 * sens * prec / (sens + prec) if (sens + prec) > 0 else 0
    return {"f1": float(f1), "sens": float(sens), "spec": float(spec),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn, "threshold": threshold}


def evaluate_elliptic_envelope(X, y, full_idx):
    """全特征 EllipticEnvelope"""
    X_full = X[:, full_idx]
    from sklearn.preprocessing import StandardScaler
    scaler = StandardScaler()
    X_s = scaler.fit_transform(X_full)
    ee = EllipticEnvelope(contamination=0.1, random_state=42, support_fraction=0.7)
    pred = ee.fit_predict(X_s)
    pred_bin = np.where(pred == -1, 1, 0)
    tp = np.sum((pred_bin == 1) & (y == 1))
    fp = np.sum((pred_bin == 1) & (y == 0))
    fn = np.sum((pred_bin == 0) & (y == 1))
    tn = np.sum((pred_bin == 0) & (y == 0))
    sens = tp / (tp + fn) if (tp + fn) > 0 else 0
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0
    f1 = 2 * sens * prec / (sens + prec) if (sens + prec) > 0 else 0
    return {"f1": float(f1), "sens": float(sens),
            "spec": float(tn / (tn + fp) if (tn + fp) > 0 else 0),
            "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)}


def main():
    print("=" * 70)
    print("Q4 留一异常 (L1O) 敏感性分析 — Round 84")
    print("=" * 70)

    women_data = load_female_data()
    print(f"孕妇总数: {len(women_data)}")

    # 分类
    abnormal_indices = []
    for i, (pid, w) in enumerate(women_data):
        if w.get("ab") and str(w.get("ab", "")).strip():
            abnormal_indices.append(i)

    print(f"正常: {len(women_data) - len(abnormal_indices)}, 异常: {len(abnormal_indices)}")
    for idx in abnormal_indices:
        pid, w = women_data[idx]
        print(f"  异常: {pid} -> {w['ab']}")

    # 特征列
    feature_names = ["z13", "z18", "z21", "zx", "xconc", "gc13", "gc18", "gc21", "bmi"]
    # 特别注意: xconc 的索引
    xconc_idx = feature_names.index("xconc")
    full_idx = list(range(len(feature_names)))

    # 1. 全量数据基准
    X_all, y_all, pids_all = extract_xy(women_data, feature_names)
    print(f"\n全量基准: {len(X_all)} 样本")
    xconc_base = evaluate_xconc_fixed(X_all, y_all, xconc_idx)
    ee_base = evaluate_elliptic_envelope(X_all, y_all, full_idx)
    print(f"  Xconc: F1={xconc_base['f1']:.4f} (thresh={xconc_base['threshold']:.4f}, "
          f"sens={xconc_base['sens']:.3f}, spec={xconc_base['spec']:.3f})")
    print(f"  EE:    F1={ee_base['f1']:.4f} (sens={ee_base['sens']:.3f}, spec={ee_base['spec']:.3f})")

    # 2. 留一异常 (L1O)
    l1o_xconc_f1 = []
    l1o_ee_f1 = []
    l1o_results = []

    for leave_idx in abnormal_indices:
        pid, w = women_data[leave_idx]
        ab_type = w["ab"]

        # 构建排除后的数据集
        subset = [women_data[i] for i in range(len(women_data)) if i != leave_idx]
        X_sub, y_sub, pids_sub = extract_xy(subset, feature_names)

        xconc_r = evaluate_xconc_fixed(X_sub, y_sub, xconc_idx)
        ee_r = evaluate_elliptic_envelope(X_sub, y_sub, full_idx)

        l1o_xconc_f1.append(xconc_r["f1"])
        l1o_ee_f1.append(ee_r["f1"])
        l1o_results.append({
            "removed_pid": pid,
            "removed_ab_type": str(ab_type),
            "xconc_f1": float(xconc_r["f1"]),
            "xconc_sens": float(xconc_r["sens"]),
            "xconc_spec": float(xconc_r["spec"]),
            "elliptic_f1": float(ee_r["f1"]),
            "elliptic_sens": float(ee_r["sens"]),
            "elliptic_spec": float(ee_r["spec"]),
            "n_remaining": int(len(X_sub)),
            "n_abnormal_remaining": int(y_sub.sum()),
        })

        print(f"  排除 {pid} ({ab_type}): Xconc F1={xconc_r['f1']:.4f}, EE F1={ee_r['f1']:.4f}")

    # 3. 统计
    print(f"\n{'=' * 50}")
    print("L1O 敏感性统计")
    print('=' * 50)
    xconc_f1_arr = np.array(l1o_xconc_f1)
    ee_f1_arr = np.array(l1o_ee_f1)

    print(f"\nXconc 阈值 F1:")
    print(f"  均值: {xconc_f1_arr.mean():.4f}")
    print(f"  标准差: {xconc_f1_arr.std():.4f}")
    print(f"  最小值: {xconc_f1_arr.min():.4f}")
    print(f"  最大值: {xconc_f1_arr.max():.4f}")
    print(f"  95% CI: [{np.percentile(xconc_f1_arr, 2.5):.4f}, {np.percentile(xconc_f1_arr, 97.5):.4f}]")

    print(f"\nEllipticEnvelope F1:")
    print(f"  均值: {ee_f1_arr.mean():.4f}")
    print(f"  标准差: {ee_f1_arr.std():.4f}")
    print(f"  最小值: {ee_f1_arr.min():.4f}")
    print(f"  最大值: {ee_f1_arr.max():.4f}")
    print(f"  95% CI: [{np.percentile(ee_f1_arr, 2.5):.4f}, {np.percentile(ee_f1_arr, 97.5):.4f}]")

    xconc_drop = xconc_base["f1"] - xconc_f1_arr.min()
    ee_drop = ee_base["f1"] - ee_f1_arr.min()
    print(f"\nXconc 最大降幅: {xconc_drop:.4f}")
    print(f"EE 最大降幅: {ee_drop:.4f}")

    # 哪个异常影响最大？
    worst_xconc = l1o_results[int(np.argmin(l1o_xconc_f1))]
    worst_ee = l1o_results[int(np.argmin(l1o_ee_f1))]
    print(f"\nXconc 最敏感异常: {worst_xconc['removed_pid']} ({worst_xconc['removed_ab_type']}), "
          f"F1 drops to {worst_xconc['xconc_f1']:.4f}")
    print(f"EE 最敏感异常: {worst_ee['removed_pid']} ({worst_ee['removed_ab_type']}), "
          f"F1 drops to {worst_ee['elliptic_f1']:.4f}")

    # 4. 结论
    xconc_robust = bool(xconc_f1_arr.std() < 0.02)
    ee_robust = bool(ee_f1_arr.std() < 0.05)
    xconc_always_beats_ee = bool(all(x > e for x, e in zip(l1o_xconc_f1, l1o_ee_f1)))

    print(f"\n{'=' * 50}")
    print("结论")
    print('=' * 50)
    print(f"Xconc 阈值稳定性: {'✅ 稳健' if xconc_robust else '⚠️ 敏感'} (σ={xconc_f1_arr.std():.4f})")
    print(f"EE 稳定性: {'✅ 稳健' if ee_robust else '⚠️ 敏感'} (σ={ee_f1_arr.std():.4f})")
    print(f"Xconc 始终优于 EE: {'✅ 是' if xconc_always_beats_ee else '❌ 否'}")

    output = {
        "round": 84,
        "n_women": len(women_data),
        "n_abnormal": len(abnormal_indices),
        "baseline": {
            "xconc": xconc_base,
            "elliptic_envelope": ee_base,
        },
        "l1o_statistics": {
            "xconc_f1_mean": float(xconc_f1_arr.mean()),
            "xconc_f1_std": float(xconc_f1_arr.std()),
            "xconc_f1_min": float(xconc_f1_arr.min()),
            "xconc_f1_max": float(xconc_f1_arr.max()),
            "xconc_f1_ci95": [float(np.percentile(xconc_f1_arr, 2.5)),
                              float(np.percentile(xconc_f1_arr, 97.5))],
            "ee_f1_mean": float(ee_f1_arr.mean()),
            "ee_f1_std": float(ee_f1_arr.std()),
            "ee_f1_min": float(ee_f1_arr.min()),
            "ee_f1_max": float(ee_f1_arr.max()),
            "ee_f1_ci95": [float(np.percentile(ee_f1_arr, 2.5)),
                           float(np.percentile(ee_f1_arr, 97.5))],
        },
        "l1o_results": l1o_results,
        "worst_case_xconc": worst_xconc,
        "worst_case_ee": worst_ee,
        "conclusion": {
            "xconc_robust": xconc_robust,
            "ee_robust": ee_robust,
            "xconc_always_beats_ee": xconc_always_beats_ee,
            "interpretation": f"Xconc F1 σ={xconc_f1_arr.std():.4f}, "
                             f"EE F1 σ={ee_f1_arr.std():.4f}. "
                             + ("Xconc 阈值对个体异常稳健。" if xconc_robust else "Xconc 阈值受个别异常影响较大。")
                             + ("EllipticEnvelope 对异常样本敏感，不宜单独使用。" if not ee_robust
                                else "EllipticEnvelope 稳健。")
        }
    }

    out_path = OUT_DIR / "q4_l1o_sensitivity_r84.json"
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n结果保存: {out_path}")


if __name__ == "__main__":
    main()
