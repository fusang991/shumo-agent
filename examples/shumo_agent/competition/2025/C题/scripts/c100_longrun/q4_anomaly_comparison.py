"""
Q4 异常检测方法综合比较 — Round 74

比较6种无监督异常检测方法 + Xconc阈值基准:
1. Xconc < -0.024 (基准)
2. One-Class SVM (现有)
3. Isolation Forest
4. Local Outlier Factor (LOF)
5. Elliptic Envelope (稳健协方差)
6. Histogram-based Outlier Score (HBOS)
7. 集成投票 (多数表决)
"""
import json, warnings
from pathlib import Path
from collections import Counter

import numpy as np
import openpyxl

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main():
    print("=" * 70)
    print("Q4 异常检测方法综合比较 — Round 74")
    print("=" * 70)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    h2i = {h: i for i, h in enumerate(headers)}

    # 按孕妇聚合 (首次检测)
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

    # 特征构造
    feature_sets = {
        "Z_scores": ["z13", "z18", "z21", "zx"],
        "Z+Xconc": ["z13", "z18", "z21", "zx", "xconc"],
        "Z+Xconc+BMI": ["z13", "z18", "z21", "zx", "xconc", "bmi"],
        "GC_only": ["gc13", "gc18", "gc21"],
        "Full": ["z13", "z18", "z21", "zx", "xconc", "gc13", "gc18", "gc21", "bmi"],
    }

    def to_float(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return np.nan
        return float(v)

    # 构造数据集
    records = []
    for pid, w in women.items():
        is_abnormal = w["ab"] is not None  # 非None=有非整倍体
        feats = {}
        for fset_name, fnames in feature_sets.items():
            feats[fset_name] = [to_float(w[f]) for f in fnames]
        records.append({
            "pid": pid,
            "is_abnormal": is_abnormal,
            "features": feats,
            "xconc": to_float(w["xconc"]),
            "ab_type": w["ab"],
        })

    # 全特征默认
    default_set = "Z+Xconc"

    # 提取数据
    X_dict = {}
    y = np.array([r["is_abnormal"] for r in records], dtype=int)
    pids = [r["pid"] for r in records]
    n_abnormal = sum(y)
    n_normal = len(y) - n_abnormal
    print(f"总样本: {len(records)}, 正常: {n_normal}, 异常: {n_abnormal}")

    results = {}

    # ─── 基准: Xconc 阈值 ───
    print(f"\n{'─' * 70}")
    print("【基准: Xconc 单阈值】")
    thresholds = np.arange(-0.050, 0.0, 0.002)
    best_f1 = -1
    best_t = None
    best_metrics = None

    for t in thresholds:
        pred = np.array([1 if r["xconc"] < t else 0 for r in records])
        tp = np.sum((y == 1) & (pred == 1))
        fp = np.sum((y == 0) & (pred == 1))
        fn = np.sum((y == 1) & (pred == 0))
        tn = np.sum((y == 0) & (pred == 0))
        sens = tp / (tp + fn) if (tp + fn) > 0 else 0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
        if f1 > best_f1:
            best_f1 = f1
            best_t = t
            best_metrics = {"sens": sens, "spec": spec, "prec": prec, "f1": f1, "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)}

    print(f"  最优阈值: Xconc < {best_t:.4f}")
    print(f"  敏感度: {best_metrics['sens']:.4f}, 特异度: {best_metrics['spec']:.4f}")
    print(f"  精确率: {best_metrics['prec']:.4f}, F1: {best_metrics['f1']:.4f}")
    results["Xconc_threshold"] = {**best_metrics, "threshold": float(best_t)}

    # ─── 异常检测方法 ───
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
    from sklearn.covariance import EllipticEnvelope
    from sklearn.svm import OneClassSVM

    # 预处理: 归一化, 去NaN
    def preprocess(fset_name):
        X = np.array([r["features"][fset_name] for r in records])
        # 去NaN (用均值填充)
        col_means = np.nanmean(X, axis=0)
        inds = np.where(np.isnan(X))
        X[inds] = np.take(col_means, inds[1])
        # 标准化
        X = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-10)
        return X

    methods = {
        "OneClassSVM": lambda: OneClassSVM(nu=0.05, kernel="rbf", gamma="scale"),
        "IsolationForest": lambda: IsolationForest(n_estimators=200, contamination=0.05, random_state=42),
        "LOF": lambda: LocalOutlierFactor(n_neighbors=20, contamination=0.05, novelty=False),
        "EllipticEnvelope": lambda: EllipticEnvelope(contamination=0.05, random_state=42),
    }

    # LOF 特殊处理: 需要先fit_predict, 然后对全数据预测
    for feature_set in ["Z+Xconc", "Z_scores", "Full"]:
        print(f"\n{'─' * 70}")
        print(f"【特征集: {feature_set}】")
        print(f"{'─' * 70}")

        X = preprocess(feature_set)
        print(f"  特征维度: {X.shape[1]}")

        for method_name, method_fn in methods.items():
            try:
                if method_name == "LOF":
                    # LOF 的 novelty 模式需要先fit, 但这里我们直接用fit_predict
                    lof = LocalOutlierFactor(n_neighbors=20, contamination=0.05)
                    raw_pred = lof.fit_predict(X)
                    # LOF: 1=inlier, -1=outlier
                    pred = np.array([1 if p == -1 else 0 for p in raw_pred])
                else:
                    model = method_fn()
                    model.fit(X)
                    raw_pred = model.predict(X)
                    # Most sklearn: 1=inlier, -1=outlier
                    pred = np.array([1 if p == -1 else 0 for p in raw_pred])

                tp = np.sum((y == 1) & (pred == 1))
                fp = np.sum((y == 0) & (pred == 1))
                fn = np.sum((y == 1) & (pred == 0))
                tn = np.sum((y == 0) & (pred == 0))
                sens = tp / (tp + fn) if (tp + fn) > 0 else 0
                spec = tn / (tn + fp) if (tn + fp) > 0 else 0
                prec = tp / (tp + fp) if (tp + fp) > 0 else 0
                f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0

                print(f"  {method_name:<20}: Sens={sens:.4f}, Spec={spec:.4f}, Prec={prec:.4f}, F1={f1:.4f}")
                results[f"{method_name}_{feature_set}"] = {
                    "sens": float(sens), "spec": float(spec), "prec": float(prec),
                    "f1": float(f1), "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
                    "feature_set": feature_set,
                }
            except Exception as e:
                print(f"  {method_name:<20}: 失败 ({e})")

    # ─── HBOS 实现 ───
    print(f"\n{'─' * 70}")
    print("【HBOS (Histogram-based Outlier Score)】")
    print(f"{'─' * 70}")

    def hbos(X, contamination=0.05):
        """Simple HBOS implementation."""
        n, d = X.shape
        scores = np.zeros(n)
        for j in range(d):
            col = X[:, j]
            k = int(np.sqrt(n))
            if k < 2:
                k = 2
            # Bin width by Scott's rule
            bin_width = 3.5 * np.std(col) / (n ** (1/3))
            if bin_width < 0.01:
                bin_width = 0.01
            bins = int((col.max() - col.min()) / bin_width)
            bins = max(min(bins, 20), 5)
            hist, edges = np.histogram(col, bins=bins, density=True)
            # Height of bin for each point
            inds = np.digitize(col, edges) - 1
            inds = np.clip(inds, 0, len(hist) - 1)
            bin_heights = hist[inds]
            bin_heights = np.maximum(bin_heights, 1e-10)
            scores += np.log(1.0 / bin_heights)
        scores = scores / d  # normalize by dimension
        # Threshold for contamination
        threshold = np.percentile(scores, (1 - contamination) * 100)
        pred = np.array([1 if s >= threshold else 0 for s in scores])
        return pred, scores

    for feature_set in ["Z+Xconc", "Z_scores", "Full"]:
        X = preprocess(feature_set)
        pred, hbos_scores = hbos(X, contamination=0.05)
        tp = np.sum((y == 1) & (pred == 1))
        fp = np.sum((y == 0) & (pred == 1))
        fn = np.sum((y == 1) & (pred == 0))
        tn = np.sum((y == 0) & (pred == 0))
        sens = tp / (tp + fn) if (tp + fn) > 0 else 0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
        print(f"  HBOS_{feature_set:<15}: Sens={sens:.4f}, Spec={spec:.4f}, Prec={prec:.4f}, F1={f1:.4f}")
        results[f"HBOS_{feature_set}"] = {
            "sens": float(sens), "spec": float(spec), "prec": float(prec),
            "f1": float(f1), "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
            "feature_set": feature_set,
        }

    # ─── 集成投票 ───
    print(f"\n{'─' * 70}")
    print("【集成投票 (多数表决, Z+Xconc特征)】")
    print(f"{'─' * 70}")

    X = preprocess("Z+Xconc")
    all_preds = []
    for method_name, method_fn in methods.items():
        try:
            if method_name == "LOF":
                lof = LocalOutlierFactor(n_neighbors=20, contamination=0.05)
                raw_pred = lof.fit_predict(X)
                pred = np.array([1 if p == -1 else 0 for p in raw_pred])
            else:
                model = method_fn()
                model.fit(X)
                raw_pred = model.predict(X)
                pred = np.array([1 if p == -1 else 0 for p in raw_pred])
            all_preds.append(pred)
        except:
            pass

    # HBOS тоже
    pred_hbos, _ = hbos(X, contamination=0.05)
    all_preds.append(pred_hbos)

    # Also add Xconc threshold
    xconc_pred = np.array([1 if r["xconc"] < best_t else 0 for r in records])
    all_preds.append(xconc_pred)

    all_preds = np.array(all_preds)
    ensemble_vote = np.sum(all_preds, axis=0)
    # Try majority (>= half)
    for threshold in range(1, len(all_preds) + 1):
        pred = (ensemble_vote >= threshold).astype(int)
        tp = np.sum((y == 1) & (pred == 1))
        fp = np.sum((y == 0) & (pred == 1))
        fn = np.sum((y == 1) & (pred == 0))
        tn = np.sum((y == 0) & (pred == 0))
        sens = tp / (tp + fn) if (tp + fn) > 0 else 0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
        print(f"  投票≥{threshold}/{len(all_preds)}: Sens={sens:.4f}, Spec={spec:.4f}, "
              f"Prec={prec:.4f}, F1={f1:.4f}")
        results[f"Ensemble_vote_{threshold}"] = {
            "sens": float(sens), "spec": float(spec), "prec": float(prec),
            "f1": float(f1), "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
        }

    # ─── 总结排行榜 ───
    print(f"\n{'═' * 70}")
    print("【方法排行榜 (按F1)】")
    print(f"{'═' * 70}")
    print(f"  {'排名':<6} {'方法':<30} {'F1':<8} {'Sens':<8} {'Spec':<8} {'Prec':<8}")
    print(f"  {'-'*6} {'-'*30} {'-'*8} {'-'*8} {'-'*8} {'-'*8}")

    sorted_methods = sorted(results.items(), key=lambda x: -x[1]["f1"])
    for rank, (name, m) in enumerate(sorted_methods[:15], 1):
        print(f"  {rank:<6} {name:<30} {m['f1']:<8.4f} {m['sens']:<8.4f} {m['spec']:<8.4f} {m['prec']:<8.4f}")

    # ─── 结论 ───
    best_method = max(results, key=lambda k: results[k]["f1"])
    print(f"\n  最优方法: {best_method} (F1={results[best_method]['f1']:.4f})")
    print(f"  Xconc 阈值排名: {sum(1 for _, m in sorted_methods if m['f1'] > results['Xconc_threshold']['f1'])+1}/{len(results)}")

    # Determine if Xconc threshold is still best
    xconc_f1 = results["Xconc_threshold"]["f1"]
    better_methods = [(n, m) for n, m in sorted_methods if m["f1"] > xconc_f1 + 0.01]
    conclusion = {
        "xconc_threshold_f1": xconc_f1,
        "best_method": best_method,
        "best_f1": results[best_method]["f1"],
        "n_methods_better_than_xconc": len(better_methods),
        "better_methods": better_methods[:5],
        "recommendation": (
            "Xconc阈值仍为最优或接近最优方案" if len(better_methods) <= 1
            else f"发现{len(better_methods)}种方法优于Xconc阈值, 建议进一步验证"
        ),
    }
    print(f"\n  结论: {conclusion['recommendation']}")
    print(f"  优于Xconc阈值的方法数: {len(better_methods)}")

    # Save
    output = {
        "round": 74,
        "n_samples": len(records),
        "n_normal": int(n_normal),
        "n_abnormal": int(n_abnormal),
        "results": {k: v for k, v in results.items()},
        "ranking": [(name, float(results[name]["f1"])) for name, _ in sorted_methods],
        "conclusion": conclusion,
    }

    out_path = OUT_DIR / "q4_anomaly_comparison_r74.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")


if __name__ == "__main__":
    main()
