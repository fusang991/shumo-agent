"""
Q4 EllipticEnvelope Bootstrap 稳定性评估 — Round 87

用 Bootstrap 重采样 (B=1000) 量化 EllipticEnvelope 和 Xconc 阈值的
F1 统计不确定性，判断 EE F1=0.500 是否显著优于 Xconc F1=0.412。
"""
import json, warnings
from pathlib import Path
from collections import OrderedDict

import numpy as np
import openpyxl
from sklearn.covariance import EllipticEnvelope
from sklearn.preprocessing import StandardScaler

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
            "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def evaluate_elliptic_envelope(X_train, y_train, X_test, y_test, full_idx,
                                contamination=0.1, random_state=None):
    """全特征 EllipticEnvelope，训练和测试可分"""
    X_tr = X_train[:, full_idx]
    X_te = X_test[:, full_idx]
    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_tr)
    X_te_s = scaler.transform(X_te)
    ee = EllipticEnvelope(contamination=contamination,
                          random_state=random_state,
                          support_fraction=0.7)
    ee.fit(X_tr_s)
    pred = ee.predict(X_te_s)
    pred_bin = np.where(pred == -1, 1, 0)
    tp = np.sum((pred_bin == 1) & (y_test == 1))
    fp = np.sum((pred_bin == 1) & (y_test == 0))
    fn = np.sum((pred_bin == 0) & (y_test == 1))
    tn = np.sum((pred_bin == 0) & (y_test == 0))
    sens = tp / (tp + fn) if (tp + fn) > 0 else 0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0
    f1 = 2 * sens * prec / (sens + prec) if (sens + prec) > 0 else 0
    return {"f1": float(f1), "sens": float(sens), "spec": float(spec),
            "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)}


def main():
    B = 1000  # Bootstrap 迭代次数
    np.random.seed(42)
    rng = np.random.RandomState(42)

    print("=" * 70)
    print("Q4 EllipticEnvelope Bootstrap 稳定性评估 — Round 87")
    print(f"Bootstrap 迭代: {B}")
    print("=" * 70)

    women_data = load_female_data()
    print(f"孕妇总数: {len(women_data)}")

    # 特征设定
    feature_names = ["z13", "z18", "z21", "zx", "xconc", "gc13", "gc18", "gc21", "bmi"]
    xconc_idx = feature_names.index("xconc")
    full_idx = list(range(len(feature_names)))

    # 提取完整数据
    X_all, y_all, pids_all = extract_xy(women_data, feature_names)
    n = len(X_all)
    n_abnormal = int(y_all.sum())
    print(f"有效样本: {n} (异常: {n_abnormal})")

    # --- 基准: 全量数据上的 Xconc 和 EE ---
    X_full, y_full = X_all, y_all
    xconc_base = evaluate_xconc_fixed(X_full, y_full, xconc_idx)
    # EE 基准: fit + predict on full data (单次)
    ee_base = evaluate_elliptic_envelope(X_full, y_full, X_full, y_full, full_idx,
                                          random_state=42)
    print(f"\n全量基准:")
    print(f"  Xconc: F1={xconc_base['f1']:.4f} (sens={xconc_base['sens']:.3f}, spec={xconc_base['spec']:.3f})")
    print(f"  EE:    F1={ee_base['f1']:.4f} (sens={ee_base['sens']:.3f}, spec={ee_base['spec']:.3f})")

    # --- Bootstrap ---
    xconc_f1_list = []
    xconc_sens_list = []
    xconc_spec_list = []
    ee_f1_list = []
    ee_sens_list = []
    ee_spec_list = []

    print(f"\nBootstrap 进度: ", end="", flush=True)
    for b in range(B):
        if b % 100 == 0 and b > 0:
            print(f"{b}", end="", flush=True)
        elif b % 50 == 0:
            print(".", end="", flush=True)

        # 有放回重采样
        idx = rng.randint(0, n, size=n)
        X_bs = X_all[idx]
        y_bs = y_all[idx]

        # Xconc 阈值 (在 bootstrap 样本上评估)
        xc = evaluate_xconc_fixed(X_bs, y_bs, xconc_idx)
        xconc_f1_list.append(xc["f1"])
        xconc_sens_list.append(xc["sens"])
        xconc_spec_list.append(xc["spec"])

        # EE (fit on bootstrap, evaluate on bootstrap)
        # 注意: contamination 自适应可调，此处固定 0.1
        ee_r = evaluate_elliptic_envelope(X_bs, y_bs, X_bs, y_bs, full_idx,
                                           random_state=b)
        ee_f1_list.append(ee_r["f1"])
        ee_sens_list.append(ee_r["sens"])
        ee_spec_list.append(ee_r["spec"])

    print(" DONE")
    print()

    # --- 统计 ---
    xc_arr = np.array(xconc_f1_list)
    ee_arr = np.array(ee_f1_list)

    print("=" * 60)
    print("Bootstrap 结果 (B=1000)")
    print("=" * 60)

    def bootstrap_ci(arr, alpha=0.05):
        """百分位 Bootstrap CI"""
        lo = np.percentile(arr, 100 * alpha / 2)
        hi = np.percentile(arr, 100 * (1 - alpha / 2))
        return float(lo), float(hi)

    print(f"\nXconc 阈值 F1:")
    print(f"  均值±标准差: {xc_arr.mean():.4f} ± {xc_arr.std():.4f}")
    lo, hi = bootstrap_ci(xc_arr)
    print(f"  95% CI: [{lo:.4f}, {hi:.4f}]")
    print(f"  中位数: {np.median(xc_arr):.4f}")

    print(f"\nEllipticEnvelope F1:")
    print(f"  均值±标准差: {ee_arr.mean():.4f} ± {ee_arr.std():.4f}")
    lo, hi = bootstrap_ci(ee_arr)
    print(f"  95% CI: [{lo:.4f}, {hi:.4f}]")
    print(f"  中位数: {np.median(ee_arr):.4f}")

    # 差异分布
    diff = ee_arr - xc_arr
    print(f"\nEE - Xconc F1 差异:")
    print(f"  均值±标准差: {diff.mean():.4f} ± {diff.std():.4f}")
    lo, hi = bootstrap_ci(diff)
    print(f"  95% CI: [{lo:.4f}, {hi:.4f}]")
    p_ee_better = float((diff > 0).mean())
    print(f"  P(EE > Xconc): {p_ee_better:.3f}")

    # 解释
    ci_lo, ci_hi = bootstrap_ci(diff)
    if ci_lo > 0:
        print(f"\n  ✅ EE 显著优于 Xconc (差异 95% CI 全部 > 0)")
    elif ci_hi < 0:
        print(f"\n  ❌ Xconc 显著优于 EE (差异 95% CI 全部 < 0)")
    else:
        print(f"\n  ⚠️ 无显著差异: 差异的 95% CI 包含 0")
        overlap = float(((ci_lo < 0) and (ci_hi > 0)))
        print(f"    区间跨零, 不可声明任一方法显著优于另一")

    # 灵敏度/特异性 Bootstrap
    print(f"\nXconc 敏感度: mean={np.mean(xconc_sens_list):.3f} ± {np.std(xconc_sens_list):.3f}")
    print(f"Xconc 特异度: mean={np.mean(xconc_spec_list):.3f} ± {np.std(xconc_spec_list):.3f}")
    print(f"EE 敏感度:    mean={np.mean(ee_sens_list):.3f} ± {np.std(ee_sens_list):.3f}")
    print(f"EE 特异度:    mean={np.mean(ee_spec_list):.3f} ± {np.std(ee_spec_list):.3f}")

    # --- 输出 ---
    output = {
        "round": 87,
        "n_bootstrap": B,
        "n_samples": n,
        "n_abnormal": n_abnormal,
        "baseline": {
            "xconc": xconc_base,
            "elliptic_envelope": ee_base,
        },
        "bootstrap_statistics": {
            "xconc": {
                "f1_mean": float(xc_arr.mean()),
                "f1_std": float(xc_arr.std()),
                "f1_median": float(np.median(xc_arr)),
                "f1_ci95": list(bootstrap_ci(xc_arr)),
                "sens_mean": float(np.mean(xconc_sens_list)),
                "spec_mean": float(np.mean(xconc_spec_list)),
            },
            "elliptic_envelope": {
                "f1_mean": float(ee_arr.mean()),
                "f1_std": float(ee_arr.std()),
                "f1_median": float(np.median(ee_arr)),
                "f1_ci95": list(bootstrap_ci(ee_arr)),
                "sens_mean": float(np.mean(ee_sens_list)),
                "spec_mean": float(np.mean(ee_spec_list)),
            },
            "difference": {
                "ee_minus_xconc_mean": float(diff.mean()),
                "ee_minus_xconc_std": float(diff.std()),
                "ee_minus_xconc_ci95": list(bootstrap_ci(diff)),
                "p_ee_better": float(p_ee_better),
            }
        },
        "conclusion": {
            "significant_difference": "none" if (ci_lo < 0 and ci_hi > 0) else ("ee_better" if ci_lo > 0 else "xconc_better"),
            "interpretation": (
                f"EE F1={ee_base['f1']:.4f} vs Xconc F1={xconc_base['f1']:.4f}. "
                f"Bootstrap 95% CI: EE [{bootstrap_ci(ee_arr)[0]:.4f}, {bootstrap_ci(ee_arr)[1]:.4f}], "
                f"Xconc [{bootstrap_ci(xc_arr)[0]:.4f}, {bootstrap_ci(xc_arr)[1]:.4f}]. "
                f"差异 95% CI: [{bootstrap_ci(diff)[0]:.4f}, {bootstrap_ci(diff)[1]:.4f}]. "
                + ("EE 与 Xconc 的 F1 范围高度重叠，不可声明任一显著优于另一。" if (ci_lo < 0 and ci_hi > 0)
                   else ("EE 显著优于 Xconc。" if ci_lo > 0 else "Xconc 显著优于 EE。"))
            )
        },
        "parameters": {
            "contamination": 0.1,
            "support_fraction": 0.7,
            "xconc_threshold": -0.024,
        }
    }

    out_path = OUT_DIR / "q4_ee_bootstrap_r87.json"
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n结果保存: {out_path}")


if __name__ == "__main__":
    main()
