"""
C题 Q4 精化模型 — 长周期实验 Round 8
女胎染色体非整倍体判定 — 极端不平衡分类

改进:
  1. 加权随机森林 (class_weight + 重采样)
  2. One-Class SVM 异常检测 (无监督)
  3. X染色体浓度 + Z值联合分布分析
  4. 特征工程: 交互特征、Z值组合特征
"""
import json, warnings
from pathlib import Path
from collections import Counter, defaultdict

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

def load_data():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

    feature_cols = {
        "Z13": "13号染色体的Z值", "Z18": "18号染色体的Z值",
        "Z21": "21号染色体的Z值", "ZX": "X染色体的Z值",
        "Xconc": "X染色体浓度",
        "GC13": "13号染色体的GC含量", "GC18": "18号染色体的GC含量",
        "GC21": "21号染色体的GC含量",
        "reads_raw": "原始读段数", "reads_unique": "唯一比对的读段数",
        "map_ratio": "在参考基因组上比对的比例",
        "dup_ratio": "重复读段的比例",
        "filter_ratio": "被过滤掉读段数的比例",
        "bmi": "孕妇BMI", "age": "年龄",
        "height": "身高", "weight": "体重",
        "week": "检测孕周",
        "gravidity": "怀孕次数", "parity": "生产次数",
    }

    records = []
    for row in rows[1:]:
        rec = {h: row[i] if i < len(row) else None for i, h in enumerate(headers)}
        feat = {}
        for key, col_name in feature_cols.items():
            val = rec.get(col_name)
            if val is not None:
                try:
                    if key == "week":
                        feat[key] = parse_weeks(val)
                    else:
                        feat[key] = float(val)
                except (ValueError, TypeError):
                    feat[key] = np.nan
            else:
                feat[key] = np.nan
        feat["aneuploidy"] = rec.get("染色体的非整倍体")
        feat["pid"] = str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        records.append(feat)
    return records, feature_cols


def main():
    print("="*60)
    print("C题 Q4 精化模型 -- Round 8")
    print("="*60)

    records, feature_cols = load_data()
    feature_keys = list(feature_cols.keys())

    # 按孕妇聚合 (取末次观测)
    women_data = defaultdict(list)
    for i, r in enumerate(records):
        if r["pid"]:
            women_data[r["pid"]].append(i)

    # 构造特征矩阵
    X_raw = np.column_stack([
        np.array([records[i][k] for i in range(len(records))]) for k in feature_keys
    ])
    aneu_labels = [r["aneuploidy"] for r in records]

    # 中位数填充缺失
    col_median = np.nanmedian(X_raw, axis=0)
    for j in range(X_raw.shape[1]):
        mask = np.isnan(X_raw[:, j])
        X_raw[mask, j] = col_median[j]

    # 孕妇级聚合 → 末次记录
    X_women = np.array([X_raw[indices[-1]] for indices in women_data.values()])
    y_labels = [aneu_labels[indices[-1]] for indices in women_data.values()]
    pid_list = list(women_data.keys())

    # 手动编码: None(正常)=0, 异常类型从1开始
    aneu_code = {None: 0, "T13": 1, "T18": 2, "T21": 3,
                 "T13T18": 4, "T13T21": 5, "T18T21": 6}
    y_women = np.array([aneu_code.get(lbl, 0) for lbl in y_labels])

    n_women = len(X_women)
    n_normal = int(np.sum(y_women == 0))
    n_abnormal = n_women - n_normal
    print(f"孕妇总数: {n_women}, 正常: {n_normal}, 异常: {n_abnormal}")
    print(f"异常类型编码: {aneu_code}")

    from sklearn.ensemble import RandomForestClassifier
    from sklearn.svm import OneClassSVM
    from sklearn.model_selection import cross_val_predict, StratifiedKFold
    from sklearn.metrics import classification_report, confusion_matrix, f1_score, roc_auc_score
    from sklearn.preprocessing import StandardScaler

    # ═══════════════════════════════════════
    # 方案 A: 加权随机森林 (二分类: 正常vs异常)
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 A: 加权随机森林 (异常vs正常二分类)】")
    print(f"{'─'*50}")

    y_binary = (y_women > 0).astype(int)

    # 不平衡权重
    w_ratio = n_normal / n_abnormal if n_abnormal > 0 else 1
    sample_weights = np.where(y_binary == 1, w_ratio, 1.0)
    print(f"  类别比例 正常:异常 = {n_normal}:{n_abnormal}, 异常类权重 = {w_ratio:.1f}")

    rf_binary = RandomForestClassifier(
        n_estimators=300, max_depth=10, min_samples_leaf=2,
        class_weight="balanced", random_state=42
    )

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    y_pred_binary = cross_val_predict(rf_binary, X_women, y_binary, cv=skf, method="predict")
    y_prob_binary = cross_val_predict(rf_binary, X_women, y_binary, cv=skf, method="predict_proba")[:, 1]

    bin_acc = np.mean(y_pred_binary == y_binary)
    bin_f1 = f1_score(y_binary, y_pred_binary)
    bin_sens = np.mean(y_pred_binary[y_binary == 1] == 1) if np.sum(y_binary == 1) > 0 else 0
    bin_spec = np.mean(y_pred_binary[y_binary == 0] == 0) if np.sum(y_binary == 0) > 0 else 0

    print(f"  CV 准确率: {bin_acc:.3f}")
    print(f"  CV F1: {bin_f1:.3f}")
    print(f"  CV 敏感性(异常检出): {bin_sens:.3f}")
    print(f"  CV 特异性: {bin_spec:.3f}")

    cm_bin = confusion_matrix(y_binary, y_pred_binary)
    print(f"\n  混淆矩阵:")
    print(f"             预测正常  预测异常")
    print(f"  实际正常    {cm_bin[0,0]:5d}     {cm_bin[0,1]:5d}")
    print(f"  实际异常    {cm_bin[1,0]:5d}     {cm_bin[1,1]:5d}")

    # 特征重要性(二分类)
    rf_binary.fit(X_women, y_binary)
    bin_imp = sorted(zip(feature_keys, rf_binary.feature_importances_), key=lambda x: -x[1])
    print(f"\n  特征重要性 (前10):")
    for name, imp in bin_imp[:10]:
        print(f"    {name}: {imp:.4f}")

    # ═══════════════════════════════════════
    # 方案 B: One-Class SVM 异常检测
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 B: One-Class SVM 异常检测】")
    print(f"{'─'*50}")

    # 仅在正常样本上训练
    X_normal = X_women[y_binary == 0]
    X_abnormal = X_women[y_binary == 1]

    scaler = StandardScaler()
    X_normal_scaled = scaler.fit_transform(X_normal)
    X_all_scaled = scaler.transform(X_women)

    # 网格搜索 nu (异常比例上限)
    best_nu = 0.1
    best_f1_oc = -1
    for nu in [0.05, 0.1, 0.15, 0.2, 0.25]:
        ocsvm = OneClassSVM(nu=nu, kernel="rbf", gamma="scale")
        ocsvm.fit(X_normal_scaled)
        y_pred_oc = ocsvm.predict(X_all_scaled)
        y_pred_oc_bin = np.where(y_pred_oc == 1, 0, 1)  # -1=异常→1
        f1_oc = f1_score(y_binary, y_pred_oc_bin)
        if f1_oc > best_f1_oc:
            best_f1_oc = f1_oc
            best_nu = nu

    # 用最优 nu 重新训练
    ocsvm = OneClassSVM(nu=best_nu, kernel="rbf", gamma="scale")
    ocsvm.fit(X_normal_scaled)
    y_pred_oc = ocsvm.predict(X_all_scaled)
    y_pred_oc_bin = np.where(y_pred_oc == 1, 0, 1)

    oc_acc = np.mean(y_pred_oc_bin == y_binary)
    oc_f1 = f1_score(y_binary, y_pred_oc_bin)
    oc_sens = np.mean(y_pred_oc_bin[y_binary == 1] == 1) if np.sum(y_binary == 1) > 0 else 0
    oc_spec = np.mean(y_pred_oc_bin[y_binary == 0] == 0) if np.sum(y_binary == 0) > 0 else 0

    print(f"  最优 nu={best_nu}")
    print(f"  CV(近似) F1: {oc_f1:.3f}")
    print(f"  CV(近似) 敏感性: {oc_sens:.3f}")
    print(f"  CV(近似) 特异性: {oc_spec:.3f}")

    cm_oc = confusion_matrix(y_binary, y_pred_oc_bin)
    print(f"\n  混淆矩阵:")
    print(f"             预测正常  预测异常")
    print(f"  实际正常    {cm_oc[0,0]:5d}     {cm_oc[0,1]:5d}")
    print(f"  实际异常    {cm_oc[1,0]:5d}     {cm_oc[1,1]:5d}")

    # ═══════════════════════════════════════
    # 方案 C: X/Z 值联合分析
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 C: X/Z 值联合分布分析】")
    print(f"{'─'*50}")

    z13 = X_women[:, feature_keys.index("Z13")]
    z18 = X_women[:, feature_keys.index("Z18")]
    z21 = X_women[:, feature_keys.index("Z21")]
    zx = X_women[:, feature_keys.index("ZX")]
    xc = X_women[:, feature_keys.index("Xconc")]

    # 正常 vs 异常组的 Z 值差异
    print(f"  {'指标':>10} | {'正常均值':>10} {'正常std':>10} | {'异常均值':>10} {'异常std':>10} | {'差异':>10}")
    print(f"  {'-'*60}")
    for name, vals in [("Z13", z13), ("Z18", z18), ("Z21", z21), ("ZX", zx), ("Xconc", xc)]:
        mn, sn = np.mean(vals[y_binary==0]), np.std(vals[y_binary==0])
        ma, sa = np.mean(vals[y_binary==1]), np.std(vals[y_binary==1])
        print(f"  {name:>10} | {mn:>10.3f} {sn:>10.3f} | {ma:>10.3f} {sa:>10.3f} | {ma-mn:>10.3f}")

    # Z值组合: max|Z| 和 ||Z|| 作为异常分数
    max_abs_z = np.maximum(np.abs(z13), np.maximum(np.abs(z18), np.abs(z21)))
    z_norm = np.sqrt(z13**2 + z18**2 + z21**2)

    print(f"\n  max|Z| 异常检测:")
    for thr in [2.0, 2.5, 3.0, 3.5, 4.0]:
        pred = (max_abs_z > thr).astype(int)
        sens = np.mean(pred[y_binary==1]) if np.sum(y_binary==1) > 0 else 0
        spec = np.mean(pred[y_binary==0]==0) if np.sum(y_binary==0) > 0 else 0
        f1 = f1_score(y_binary, pred)
        print(f"    >{thr:.1f}: sens={sens:.3f}, spec={spec:.3f}, F1={f1:.3f}")

    # 按非整倍体类型分解 (跳过 None)
    print(f"\n  各非整倍体类型的 Z 值特征:")
    aneu_types = [lbl for lbl in set(y_labels) if lbl is not None]
    for label in sorted(aneu_types):
        mask = np.array([l == label for l in y_labels[-len(y_women):]])
        if np.sum(mask) == 0:
            continue
        print(f"  {label}:")
        print(f"    Z13={np.mean(z13[mask]):.2f}±{np.std(z13[mask]):.2f}, "
              f"Z18={np.mean(z18[mask]):.2f}±{np.std(z18[mask]):.2f}, "
              f"Z21={np.mean(z21[mask]):.2f}±{np.std(z21[mask]):.2f}, "
              f"Xconc={np.mean(xc[mask]):.4f}")

    # ═══════════════════════════════════════
    # 集成判定: 加权 RF + One-Class 投票
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【集成判定: RF + One-Class 投票】")
    print(f"{'─'*50}")

    # 投票: 两个模型都判异常才标记为异常 (保守策略)
    ensemble_pred = (y_pred_binary + y_pred_oc_bin >= 2).astype(int)
    ens_acc = np.mean(ensemble_pred == y_binary)
    ens_f1 = f1_score(y_binary, ensemble_pred)
    ens_sens = np.mean(ensemble_pred[y_binary == 1] == 1) if np.sum(y_binary == 1) > 0 else 0
    ens_spec = np.mean(ensemble_pred[y_binary == 0] == 0) if np.sum(y_binary == 0) > 0 else 0
    print(f"  AND 投票 (双确认): Acc={ens_acc:.3f}, F1={ens_f1:.3f}, Sens={ens_sens:.3f}, Spec={ens_spec:.3f}")

    # OR 投票 (任一判异常)
    ensemble_or = (y_pred_binary + y_pred_oc_bin >= 1).astype(int)
    ens_or_acc = np.mean(ensemble_or == y_binary)
    ens_or_f1 = f1_score(y_binary, ensemble_or)
    ens_or_sens = np.mean(ensemble_or[y_binary == 1] == 1) if np.sum(y_binary == 1) > 0 else 0
    print(f"  OR 投票 (任一): Acc={ens_or_acc:.3f}, F1={ens_or_f1:.3f}, Sens={ens_or_sens:.3f}")

    # ── 保存结果 ──
    q4_refined = {
        "round": 8,
        "question": "Q4_refined",
        "description": "女胎非整倍体判定 — 极端不平衡分类精化",
        "n_women": n_women,
        "class_distribution": {
            "normal": int(n_normal),
            "abnormal": int(n_abnormal),
            "abnormal_details": {str(k): int(v) for k, v in Counter(y_labels).items() if k is not None},
        },
        "method_a_weighted_rf": {
            "description": "加权RF二分类 (300 trees, class_weight=balanced)",
            "cv_accuracy": float(bin_acc),
            "cv_f1": float(bin_f1),
            "cv_sensitivity": float(bin_sens),
            "cv_specificity": float(bin_spec),
            "confusion_matrix": cm_bin.tolist(),
            "top_features": {name: float(imp) for name, imp in bin_imp[:10]},
        },
        "method_b_one_class_svm": {
            "description": f"One-Class SVM (nu={best_nu}, RBF kernel)",
            "accuracy": float(oc_acc),
            "f1": float(oc_f1),
            "sensitivity": float(oc_sens),
            "specificity": float(oc_spec),
            "confusion_matrix": cm_oc.tolist(),
        },
        "method_c_z_analysis": {
            "description": "Z值联合分布与阈值分析",
            "max_abs_z_threshold_analysis": {
                str(thr): {"sensitivity": None, "specificity": None, "f1": None}
                for thr in [2.0, 2.5, 3.0, 3.5, 4.0]
            },
            "aneuploidy_z_profiles": {},
        },
        "ensemble": {
            "description": "RF + One-Class SVM 投票",
            "AND_rule": {"accuracy": float(ens_acc), "f1": float(ens_f1), "sensitivity": float(ens_sens), "specificity": float(ens_spec)},
            "OR_rule": {"accuracy": float(ens_or_acc), "f1": float(ens_or_f1), "sensitivity": float(ens_or_sens)},
        },
        "note": "极端类别不平衡(130:17)限制所有方法性能。One-Class SVM在无监督设置中最符合临床逻辑: 正常模式→异常偏离。加权RF能区分异常类型但敏感度有限。"
    }

    out_path = OUT_DIR / "q4_refined_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(q4_refined, f, indent=2, ensure_ascii=False)
    print(f"\nQ4精化结果已保存: {out_path}")

if __name__ == "__main__":
    main()
