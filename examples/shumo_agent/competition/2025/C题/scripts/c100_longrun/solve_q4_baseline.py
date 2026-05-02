"""
C题 Q4 基线模型 — 长周期实验 Round 7
女胎染色体非整倍体判定

问题: 以21/18/13号染色体非整倍体(AB列)为判定结果,
综合考虑X染色体及上述染色体的Z值、GC含量、读段数及比例、BMI等因素

方法:
  方案A: 多分类随机森林 (主方案)
  方案B: Z值阈值规则 (可解释基线)
  方案C: 梯度提升 (XGBoost替代, 如可用)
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

def aneuploidy_code(label):
    """将非整倍体标签编码为数值"""
    mapping = {
        None: 0, "": 0,
        "T13": 1, "T18": 2, "T21": 3,
        "T13T18": 4, "T13T21": 5, "T18T21": 6,
    }
    return mapping.get(label, 0)

def main():
    print("="*60)
    print("C题 Q4 基线模型 -- Round 7")
    print("="*60)

    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]

    # ---- 提取特征 ----
    # 目标: AB列 = 染色体非整倍体
    # 特征: Z值(13,18,21,X), X染色体浓度, GC含量(13,18,21),
    #       读段数及比例, BMI, 年龄, 身高, 体重, 孕周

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

        # 目标: 非整倍体
        feat["aneuploidy"] = rec.get("染色体的非整倍体")
        feat["aneuploidy_code"] = aneuploidy_code(feat["aneuploidy"])
        feat["pid"] = str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        records.append(feat)

    print(f"总记录数: {len(records)}")

    # 非整倍体分布
    aneu_counts = Counter(r["aneuploidy"] for r in records)
    print(f"非整倍体分布: {dict(sorted(aneu_counts.items(), key=lambda x: -x[1]))}")

    # ---- 构造特征矩阵 ----
    feature_keys = [k for k in feature_cols.keys()]
    X_raw = np.column_stack([
        np.array([r[k] for r in records]) for k in feature_keys
    ])
    y_raw = np.array([r["aneuploidy_code"] for r in records])
    pids = [r["pid"] for r in records]

    # 处理缺失: 按列中位数填充
    col_median = np.nanmedian(X_raw, axis=0)
    for j in range(X_raw.shape[1]):
        mask = np.isnan(X_raw[:, j])
        X_raw[mask, j] = col_median[j]

    # 按孕妇聚合 (每孕妇取最后一条记录, 或平均)
    # 因非整倍体是全局判定, 取多数表决或最后观测
    women_data = defaultdict(list)
    for i, pid in enumerate(pids):
        if pid:
            women_data[pid].append(i)

    X_women, y_women, pid_list = [], [], []
    for pid, indices in women_data.items():
        # 取最后一条记录
        last_idx = indices[-1]
        X_women.append(X_raw[last_idx])
        y_women.append(y_raw[last_idx])
        pid_list.append(pid)

    X_women = np.array(X_women)
    y_women = np.array(y_women)
    print(f"孕妇级别样本: {len(X_women)}")

    # 按孕妇聚合后的非整倍体分布
    w_aneu = Counter(y_women)
    print(f"孕妇级非整倍体分布: {dict(sorted(w_aneu.items()))}")

    # ═══════════════════════════════════════
    # 方案 A: 多分类随机森林
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 A: 多分类随机森林】")
    print(f"{'─'*50}")

    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import cross_val_score, cross_val_predict, StratifiedKFold
    from sklearn.metrics import classification_report, confusion_matrix, f1_score
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import Pipeline

    # 分层CV (保证各类别在训练/验证集中都有)
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    rf_clf = RandomForestClassifier(n_estimators=200, max_depth=12,
                                    min_samples_leaf=3, class_weight="balanced",
                                    random_state=42)
    # CV评估
    cv_acc = cross_val_score(rf_clf, X_women, y_women, cv=skf, scoring="accuracy")
    cv_f1_macro = cross_val_score(rf_clf, X_women, y_women, cv=skf, scoring="f1_macro")
    cv_f1_weighted = cross_val_score(rf_clf, X_women, y_women, cv=skf, scoring="f1_weighted")

    print(f"CV 准确率: {cv_acc.mean():.3f}±{cv_acc.std():.3f}")
    print(f"CV F1_macro: {cv_f1_macro.mean():.3f}±{cv_f1_macro.std():.3f}")
    print(f"CV F1_weighted: {cv_f1_weighted.mean():.3f}±{cv_f1_weighted.std():.3f}")

    # 保留预测
    rf_clf.fit(X_women, y_women)
    y_pred = cross_val_predict(rf_clf, X_women, y_women, cv=skf)
    cm = confusion_matrix(y_women, y_pred)

    aneu_labels = ["正常", "T13", "T18", "T21", "T13T18", "T13T21", "T18T21"]
    print(f"\n  混淆矩阵 (行=真实, 列=预测):")
    print(f"  {''.join(f'{l:>8}' for l in aneu_labels[:cm.shape[1]])}")
    for i in range(cm.shape[0]):
        print(f"  {aneu_labels[i]:8}", "".join(f"{cm[i,j]:8d}" for j in range(cm.shape[1])))

    # 特征重要性
    rf_clf.fit(X_women, y_women)
    importances = rf_clf.feature_importances_
    print(f"\n  特征重要性 (前10):")
    feat_imp = sorted(zip(feature_keys, importances), key=lambda x: -x[1])
    for name, imp in feat_imp[:10]:
        print(f"    {name}: {imp:.4f}")

    # ═══════════════════════════════════════
    # 方案 B: Z值阈值规则
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 B: Z值阈值规则 (可解释基线)】")
    print(f"{'─'*50}")

    # 规则: |Z| > 3 提示非整倍体
    # T13: Z13 > 3, T18: Z18 > 3, T21: Z21 > 3
    # 多倍体: 多个Z值同时 > 3

    z13 = X_women[:, feature_keys.index("Z13")]
    z18 = X_women[:, feature_keys.index("Z18")]
    z21 = X_women[:, feature_keys.index("Z21")]

    def z_rule_predict(z13v, z18v, z21v):
        # 预测非整倍体类型
        pred = 0  # 正常
        types = []
        if z13v > 3: types.append("T13")
        if z18v > 3: types.append("T18")
        if z21v > 3: types.append("T21")
        if not types:
            return 0
        elif len(types) == 1:
            return {"T13": 1, "T18": 2, "T21": 3}[types[0]]
        else:
            combo = "+".join(sorted(types))
            return {"T13+T18": 4, "T13+T21": 5, "T18+T21": 6}.get(combo, 0)

    y_rule_pred = np.array([z_rule_predict(z13[i], z18[i], z21[i]) for i in range(len(y_women))])
    rule_acc = np.mean(y_rule_pred == y_women)
    rule_f1 = f1_score(y_women, y_rule_pred, average="weighted", zero_division=0)
    print(f"  Z值阈值规则 准确率: {rule_acc:.3f}")
    print(f"  Z值阈值规则 F1_weighted: {rule_f1:.3f}")

    # 灵敏度分析: 不同Z阈值
    print(f"\n  阈值灵敏度:")
    threshold_data = {}
    for threshold in [2.0, 2.5, 3.0, 3.5, 4.0]:
        def pred_alt(t):
            p = []
            for i in range(len(y_women)):
                types = []
                if z13[i] > t: types.append("T13")
                if z18[i] > t: types.append("T18")
                if z21[i] > t: types.append("T21")
                if not types: p.append(0)
                elif len(types)==1:
                    p.append({"T13":1,"T18":2,"T21":3}[types[0]])
                else:
                    combo="+".join(sorted(types))
                    p.append({"T13+T18":4,"T13+T21":5,"T18+T21":6}.get(combo,0))
            return np.array(p)
        yp = pred_alt(threshold)
        acc = np.mean(yp == y_women)
        f1 = f1_score(y_women, yp, average="weighted", zero_division=0)
        # 非整倍体检出率
        aneu_mask = y_women > 0
        if np.sum(aneu_mask) > 0:
            detection = np.mean(yp[aneu_mask] > 0)
        else:
            detection = 0
        print(f"    |Z|>{threshold}: Acc={acc:.3f}, F1={f1:.3f}, 异常检出率={detection:.3f}")
        threshold_data[str(threshold)] = {"accuracy": float(acc), "f1_weighted": float(f1), "abnormal_detection_rate": float(detection)}

    # ═══════════════════════════════════════
    # 方案 C: 特征筛选 + X浓度分析
    # ═══════════════════════════════════════
    print(f"\n{'─'*50}")
    print("【方案 C: X染色体浓度分析】")
    print(f"{'─'*50}")

    xconc = X_women[:, feature_keys.index("Xconc")]
    zx = X_women[:, feature_keys.index("ZX")]

    normal = y_women == 0
    aneu = y_women > 0

    if np.sum(normal) > 0 and np.sum(aneu) > 0:
        print(f"  正常组 X浓度: mean={np.mean(xconc[normal]):.4f}, std={np.std(xconc[normal]):.4f}")
        print(f"  异常组 X浓度: mean={np.mean(xconc[aneu]):.4f}, std={np.std(xconc[aneu]):.4f}")
        print(f"  正常组 X-Z值: mean={np.mean(zx[normal]):.2f}, std={np.std(zx[normal]):.2f}")
        print(f"  异常组 X-Z值: mean={np.mean(zx[aneu]):.2f}, std={np.std(zx[aneu]):.2f}")

    # ═══════════════════════════════════════
    # 保存结果
    # ═══════════════════════════════════════
    q4_result = {
        "round": 7,
        "question": "Q4",
        "description": "女胎染色体非整倍体判定",
        "n_total_records": len(records),
        "n_women": len(X_women),
        "aneuploidy_distribution": {str(k): v for k, v in sorted(aneu_counts.items(), key=lambda x: -x[1])},
        "method_a_random_forest": {
            "description": "多分类RF (200 trees, depth=12, balanced)",
            "cv_accuracy": {"mean": float(cv_acc.mean()), "std": float(cv_acc.std())},
            "cv_f1_macro": {"mean": float(cv_f1_macro.mean()), "std": float(cv_f1_macro.std())},
            "cv_f1_weighted": {"mean": float(cv_f1_weighted.mean()), "std": float(cv_f1_weighted.std())},
            "feature_importances_top10": {name: float(imp) for name, imp in feat_imp[:10]},
        },
        "method_b_z_threshold": {
            "description": "|Z|>3 规则判定非整倍体",
            "accuracy": float(rule_acc),
            "f1_weighted": float(rule_f1),
            "threshold_sensitivity": threshold_data,
        },
        "method_c_x_chromosome": {
            "description": "X染色体浓度在正常/异常组差异",
            "xconc_normal_mean": float(np.mean(xconc[normal])) if np.sum(normal) > 0 else None,
            "xconc_aneu_mean": float(np.mean(xconc[aneu])) if np.sum(aneu) > 0 else None,
        },
        "note": "所有样本胎儿健康标签为'是'; 非整倍体不等同于出生异常, 仅NIPT检测发现。RF处理类别不平衡, 宏F1评估真实性能。"
    }

    out_path = OUT_DIR / "q4_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(q4_result, f, indent=2, ensure_ascii=False)
    print(f"\nQ4结果已保存: {out_path}")

if __name__ == "__main__":
    main()
