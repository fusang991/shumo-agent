"""
Q4 SMOTE 过采样探索 — Round 82 (手动实现 SMOTE，无需 imbalanced-learn)

对比方案:
1. Xconc < -0.024 (基准)
2. SMOTE + RF (手动SMOTE)
3. RF class_weight=balanced (已有对照)
4. 加权 RF 不同权重探索
"""
import json, warnings
from pathlib import Path
from collections import Counter

import numpy as np
import openpyxl
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import confusion_matrix
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import NearestNeighbors

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_female_data():
    """加载女胎数据，按孕妇聚合（首次检测）"""
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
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
    return list(women.values())


def prepare_features(data, feature_names):
    """提取特征矩阵和标签"""
    X, y = [], []
    for w in data:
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
    return np.array(X), np.array(y)


def manual_smote(X_minority, n_synthetic, k_neighbors=5, random_state=42):
    """手动实现 SMOTE 过采样"""
    rng = np.random.RandomState(random_state)
    n_min = len(X_minority)
    if n_min < 2:
        return X_minority  # 太少无法合成

    k = min(k_neighbors, n_min - 1)
    nn = NearestNeighbors(n_neighbors=k + 1)
    nn.fit(X_minority)
    neighbors = nn.kneighbors(X_minority, return_distance=False)[:, 1:]  # 排除自身

    synthetic = []
    for _ in range(n_synthetic):
        idx = rng.randint(n_min)
        nn_idx = neighbors[idx][rng.randint(k)]
        diff = X_minority[nn_idx] - X_minority[idx]
        gap = rng.rand()
        syn = X_minority[idx] + gap * diff
        synthetic.append(syn)

    return np.vstack([X_minority, np.array(synthetic)]) if synthetic else X_minority


def evaluate_model_cv(name, clf_or_factory, X, y, n_splits=5, n_bootstrap=100):
    """5折分层CV评价"""
    n_splits = min(n_splits, min(Counter(y).values()) * 2)
    if n_splits < 2:
        return {"error": "Not enough samples for CV", "n_abnormal": int(y.sum())}

    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    cv_scores = {"sens": [], "spec": [], "prec": [], "f1": []}

    for train_idx, test_idx in cv.split(X, y):
        X_train, X_test = X[train_idx], X[test_idx]
        y_train, y_test = y[train_idx], y[test_idx]

        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s = scaler.transform(X_test)

        if callable(clf_or_factory):
            clf = clf_or_factory(X_train_s, y_train)
        else:
            clf = clf_or_factory

        if hasattr(clf, 'fit'):
            clf.fit(X_train_s, y_train)
            y_pred = clf.predict(X_test_s)
        else:
            y_pred = clf(X_train_s, y_train, X_test_s)

        cm = confusion_matrix(y_test, y_pred)
        if cm.shape == (2, 2):
            tn, fp, fn, tp = cm.ravel()
        else:
            tp = fn = tn = fp = 0

        sens = tp / (tp + fn) if (tp + fn) > 0 else 0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        f1 = 2 * sens * prec / (sens + prec) if (sens + prec) > 0 else 0

        cv_scores["sens"].append(sens)
        cv_scores["spec"].append(spec)
        cv_scores["prec"].append(prec)
        cv_scores["f1"].append(f1)

    return {
        "sens_mean": float(np.mean(cv_scores["sens"])),
        "sens_std": float(np.std(cv_scores["sens"])),
        "spec_mean": float(np.mean(cv_scores["spec"])),
        "spec_std": float(np.std(cv_scores["spec"])),
        "prec_mean": float(np.mean(cv_scores["prec"])),
        "prec_std": float(np.std(cv_scores["prec"])),
        "f1_mean": float(np.mean(cv_scores["f1"])),
        "f1_std": float(np.std(cv_scores["f1"])),
        "n_cv_folds": len(cv_scores["f1"]),
    }


def make_smote_rf(oversample_ratio=0.5):
    """创建 SMOTE+RF 分类器工厂函数"""
    def factory(X_train, y_train):
        rng = np.random.RandomState(42)
        minority_idx = np.where(y_train == 1)[0]
        X_min = X_train[minority_idx]
        n_min = len(X_min)
        n_maj = len(y_train) - n_min
        n_target = int(n_maj * oversample_ratio)
        n_to_add = max(0, n_target - n_min)

        if n_to_add > 0 and n_min >= 2:
            X_balanced = manual_smote(X_min, n_to_add, k_neighbors=min(3, n_min - 1), random_state=42)
            y_balanced = np.concatenate([np.zeros(n_maj), np.ones(len(X_balanced))])
            X_full = np.vstack([X_train[y_train == 0], X_balanced])
        else:
            X_full = X_train
            y_balanced = y_train

        rf = RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42)
        rf.fit(X_full, y_balanced)
        return rf
    return factory


def make_weighted_rf(class_weight_ratio=5):
    """创建不同权重的RF"""
    def factory(X_train, y_train):
        rf = RandomForestClassifier(
            n_estimators=300,
            class_weight={0: 1, 1: class_weight_ratio},
            random_state=42
        )
        return rf
    return factory


def main():
    print("=" * 70)
    print("Q4 SMOTE 过采样探索 — Round 82 (手动SMOTE)")
    print("=" * 70)

    women_data = load_female_data()
    n_abnormal = sum(1 for w in women_data if w.get("ab") and str(w.get("ab", "")).strip())
    n_normal = len(women_data) - n_abnormal
    ab_types = Counter(w.get("ab", "") for w in women_data)
    print(f"孕妇总数: {len(women_data)}, 正常: {n_normal}, 异常: {n_abnormal}")
    print(f"非整倍体类型: {dict(ab_types)}")

    feature_sets = {
        "Z_scores": ["z13", "z18", "z21", "zx"],
        "Z+Xconc": ["z13", "z18", "z21", "zx", "xconc"],
        "Full": ["z13", "z18", "z21", "zx", "xconc", "gc13", "gc18", "gc21", "bmi"],
    }

    all_results = {}

    for fs_name, features in feature_sets.items():
        print(f"\n{'=' * 50}")
        print(f"特征集: {fs_name}")
        print('=' * 50)

        X, y = prepare_features(women_data, features)
        n_pos, n_neg = int(y.sum()), int(len(y) - y.sum())
        print(f"样本: {len(y)} (正常={n_neg}, 异常={n_pos})")

        if n_pos < 2:
            print("  ⚠ 跳过")
            continue

        # 1. Xconc 基线
        if "xconc" in features:
            threshold = -0.024
            y_pred = (X[:, features.index("xconc")] < threshold).astype(int)
            cm = confusion_matrix(y, y_pred)
            if cm.shape == (2, 2):
                tn, fp, fn, tp = cm.ravel()
                sens, spec = tp / (tp + fn), tn / (tn + fp)
                prec = tp / (tp + fp) if (tp + fp) > 0 else 0
                f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else 0
                all_results[f"baseline_xconc_{fs_name}"] = {
                    "sens": float(sens), "spec": float(spec), "prec": float(prec), "f1": float(f1)
                }
                print(f"  [基准] Xconc<-0.024: Sens={sens:.3f} Spec={spec:.3f} F1={f1:.3f}")

        # 2. SMOTE + RF (50% oversample)
        ratio = n_neg / n_pos  # target: abnormal = 50% of normal count
        print(f"  [SMOTE+RF] oversample_ratio={ratio:.1f}x ({int(n_pos)}→{int(n_pos + (n_neg - n_pos) * 0.5)})")
        r1 = evaluate_model_cv("smote_rf", make_smote_rf(oversample_ratio=0.5), X, y)
        if "error" not in r1:
            print(f"    CV F1={r1['f1_mean']:.3f}±{r1['f1_std']:.3f} Sens={r1['sens_mean']:.3f} Spec={r1['spec_mean']:.3f}")
            all_results[f"smote_rf_50pct_{fs_name}"] = r1

        # 3. SMOTE + RF (100% oversample = balanced)
        print(f"  [SMOTE+RF] oversample_ratio=1.0 (完全平衡)")
        r2 = evaluate_model_cv("smote_rf_bal", make_smote_rf(oversample_ratio=1.0), X, y)
        if "error" not in r2:
            print(f"    CV F1={r2['f1_mean']:.3f}±{r2['f1_std']:.3f} Sens={r2['sens_mean']:.3f} Spec={r2['spec_mean']:.3f}")
            all_results[f"smote_rf_100pct_{fs_name}"] = r2

        # 4. RF class_weight=balanced (已有)
        print(f"  [RF标准] class_weight='balanced'")
        r3 = evaluate_model_cv("rf_balanced", RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42), X, y)
        if "error" not in r3:
            print(f"    CV F1={r3['f1_mean']:.3f}±{r3['f1_std']:.3f} Sens={r3['sens_mean']:.3f} Spec={r3['spec_mean']:.3f}")
            all_results[f"rf_balanced_{fs_name}"] = r3

        # 5. RF 高权重 (ratio=10)
        print(f"  [RF加权] class_weight={{0:1, 1:10}}")
        r4 = evaluate_model_cv("rf_weight10", make_weighted_rf(10), X, y)
        if "error" not in r4:
            print(f"    CV F1={r4['f1_mean']:.3f}±{r4['f1_std']:.3f} Sens={r4['sens_mean']:.3f} Spec={r4['spec_mean']:.3f}")
            all_results[f"rf_weight10_{fs_name}"] = r4

        # 6. RF 高权重 (ratio=20)
        print(f"  [RF加权] class_weight={{0:1, 1:20}}")
        r5 = evaluate_model_cv("rf_weight20", make_weighted_rf(20), X, y)
        if "error" not in r5:
            print(f"    CV F1={r5['f1_mean']:.3f}±{r5['f1_std']:.3f} Sens={r5['sens_mean']:.3f} Spec={r5['spec_mean']:.3f}")
            all_results[f"rf_weight20_{fs_name}"] = r5

    # 排序
    print("\n" + "=" * 70)
    print("F1 排名 (CV均值)")
    print("=" * 70)
    ranking = [(k, v.get("f1_mean", v.get("f1", 0))) for k, v in all_results.items()]
    ranking.sort(key=lambda x: -x[1])
    for i, (name, f1) in enumerate(ranking, 1):
        print(f"  {i:2d}. {name:<40s} F1={f1:.4f}")

    # 结论
    baseline_f1 = None
    for k in all_results:
        if k.startswith("baseline_xconc"):
            baseline_f1 = all_results[k]["f1"]
            break

    best_smote = None
    best_any = ranking[0][1] if ranking else 0
    for k in all_results:
        if k.startswith("smote"):
            f1 = all_results[k].get("f1_mean", 0)
            if best_smote is None or f1 > best_smote[1]:
                best_smote = (k, f1)

    print(f"\n基准 Xconc F1:    {baseline_f1:.4f}" if baseline_f1 else "\n基准: N/A")
    print(f"SMOTE 最佳 F1:    {best_smote[1]:.4f} ({best_smote[0]})" if best_smote else "SMOTE: N/A")
    print(f"全局最佳 F1:      {best_any:.4f} ({ranking[0][0]})" if ranking else "N/A")

    surpass = best_smote and baseline_f1 and best_smote[1] > baseline_f1
    print(f"SMOTE 超越基准:   {'✅' if surpass else '❌'}")

    output = {
        "round": 82,
        "n_women": len(women_data),
        "n_normal": n_normal,
        "n_abnormal": n_abnormal,
        "ab_types": dict(ab_types),
        "results": all_results,
        "ranking": ranking,
        "conclusion": {
            "xconc_baseline_f1": baseline_f1,
            "best_smote_method": best_smote[0] if best_smote else None,
            "best_smote_f1": best_smote[1] if best_smote else None,
            "overall_best": ranking[0][0] if ranking else None,
            "overall_best_f1": ranking[0][1] if ranking else None,
            "smote_surpasses_baseline": surpass,
        }
    }

    out_path = OUT_DIR / "q4_smote_exploration_r82.json"
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n结果保存: {out_path}")


if __name__ == "__main__":
    main()
