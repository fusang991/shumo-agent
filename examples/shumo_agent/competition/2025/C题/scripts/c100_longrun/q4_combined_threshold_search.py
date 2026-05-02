"""
C题 Q4 女胎 Xconc + Z值 组合阈值搜索 — 长周期实验 Round 21
系统搜索最优组合判定规则, 并与现有模型对比
"""
import json, warnings
from pathlib import Path
from collections import defaultdict
from itertools import product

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
        if "w+" in w_str: w,d = w_str.split("w+"); return float(w)+float(d)/7.0
        elif "w" in w_str: return float(w_str.replace("w",""))
        else: return float(w_str)
    except: return np.nan

def load_data():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]
    feature_cols = {"Z13":"13号染色体的Z值","Z18":"18号染色体的Z值","Z21":"21号染色体的Z值",
                    "ZX":"X染色体的Z值","Xconc":"X染色体浓度"}
    records = []
    for row in rows[1:]:
        rec = {h: row[i] if i<len(row) else None for i,h in enumerate(headers)}
        feat = {}
        for key,col_name in feature_cols.items():
            val=rec.get(col_name)
            try: feat[key]=float(val) if val is not None else np.nan
            except: feat[key]=np.nan
        feat["aneuploidy"]=rec.get("染色体的非整倍体")
        feat["pid"]=str(rec["孕妇代码"]) if rec["孕妇代码"] else None
        records.append(feat)
    return records, feature_cols

class NpEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (np.integer,)): return int(obj)
        if isinstance(obj, (np.floating,)): return float(obj)
        if isinstance(obj, np.ndarray): return obj.tolist()
        return super().default(obj)

def main():
    np.random.seed(42)
    print("="*60)
    print("C题 Q4 组合阈值搜索 -- Round 21")
    print("="*60)

    records, _ = load_data()
    women_idx = defaultdict(list)
    for i,r in enumerate(records):
        if r["pid"]: women_idx[r["pid"]].append(i)

    X_raw = np.column_stack([
        np.array([records[i][k] for i in range(len(records))])
        for k in ["Z13","Z18","Z21","ZX","Xconc"]
    ])
    for j in range(X_raw.shape[1]):
        m = np.nanmedian(X_raw[:,j])
        X_raw[np.isnan(X_raw[:,j]),j] = m

    X_women = np.array([X_raw[idx[-1]] for idx in women_idx.values()])
    y_labels = [records[idx[-1]]["aneuploidy"] for idx in women_idx.values()]

    y_binary = np.array([0 if l is None else 1 for l in y_labels])
    Z13,Z18,Z21,ZX,Xconc = X_women[:,0],X_women[:,1],X_women[:,2],X_women[:,3],X_women[:,4]
    max_abs_z = np.maximum(np.abs(Z13),np.maximum(np.abs(Z18),np.abs(Z21)))

    n_total=len(X_women); n_abn=y_binary.sum(); n_norm=n_total-n_abn
    print(f"孕妇: {n_total} (正常 {n_norm}, 异常 {n_abn})")

    # ── Part 1: Xconc × max|Z| 网格搜索 ──
    print(f"\n{'─'*60}")
    print("【Part 1】Xconc × max|Z| 组合规则网格搜索")
    print(f"{'─'*60}")

    xconc_thresholds = np.arange(-0.05, 0.01, 0.002)
    maxz_thresholds = np.arange(1.0, 4.5, 0.25)

    best_f1=0; best_config=None
    results=[]
    for xc_t in xconc_thresholds:
        for mz_t in maxz_thresholds:
            pred = ((Xconc < xc_t) | (max_abs_z > mz_t)).astype(int)
            tp = ((pred==1)&(y_binary==1)).sum()
            fp = ((pred==1)&(y_binary==0)).sum()
            fn = ((pred==0)&(y_binary==1)).sum()
            sens = tp/(tp+fn) if (tp+fn)>0 else 0
            spec = fp  # false alarms
            spec_rate = (n_norm-fp)/n_norm if n_norm>0 else 0
            prec = tp/(tp+fp) if (tp+fp)>0 else 0
            f1 = 2*sens*prec/(sens+prec) if (sens+prec)>0 else 0
            results.append({"xc_t":float(xc_t),"mz_t":float(mz_t),"sens":float(sens),"spec":float(spec_rate),"f1":float(f1)})
            if f1>best_f1:
                best_f1=f1; best_config={"xc_t":float(xc_t),"mz_t":float(mz_t),"sens":float(sens),"spec":float(spec_rate),"f1":float(f1)}

    print(f"  最佳组合: Xconc < {best_config['xc_t']:.3f} OR |Z| > {best_config['mz_t']:.1f}")
    print(f"  F1={best_config['f1']:.3f}, Sens={best_config['sens']:.3f}, Spec={best_config['spec']:.3f}")

    # 对比 AND 规则
    best_and_f1=0; best_and=None
    for xc_t in xconc_thresholds:
        for mz_t in maxz_thresholds:
            pred = ((Xconc < xc_t) & (max_abs_z > mz_t)).astype(int)
            tp = ((pred==1)&(y_binary==1)).sum()
            fp = ((pred==1)&(y_binary==0)).sum()
            fn = ((pred==0)&(y_binary==1)).sum()
            sens = tp/(tp+fn) if (tp+fn)>0 else 0
            prec = tp/(tp+fp) if (tp+fp)>0 else 0
            f1 = 2*sens*prec/(sens+prec) if (sens+prec)>0 else 0
            spec_rate = (n_norm-fp)/n_norm if n_norm>0 else 0
            if f1>best_and_f1:
                best_and_f1=f1; best_and={"xc_t":float(xc_t),"mz_t":float(mz_t),"sens":float(sens),"spec":float(spec_rate),"f1":float(f1)}

    print(f"\n  最佳 AND 规则: Xconc < {best_and['xc_t']:.3f} AND |Z| > {best_and['mz_t']:.1f}")
    print(f"  F1={best_and['f1']:.3f}, Sens={best_and['sens']:.3f}, Spec={best_and['spec']:.3f}")

    # ── Part 2: 单变量最佳阈值 ──
    print(f"\n{'─'*60}")
    print("【Part 2】单变量最佳阈值")
    print(f"{'─'*60}")

    for name, vals in [("Xconc", Xconc), ("max|Z|", max_abs_z), ("ZX", ZX), ("Z21", Z21)]:
        best_t=None; best_f1_v=0
        if name=="Xconc":
            ts = np.arange(-0.06, 0.02, 0.002)
            pred_fn = lambda v,t: (v < t).astype(int)
        elif name=="max|Z|":
            ts = np.arange(0.5, 5.0, 0.2)
            pred_fn = lambda v,t: (v > t).astype(int)
        elif name=="ZX":
            ts = np.arange(-5, 5, 0.2)
            pred_fn = lambda v,t: (abs(v) > t).astype(int)
        else:  # Z21
            ts = np.arange(-5, 5, 0.2)
            pred_fn = lambda v,t: (abs(v) > t).astype(int)

        for t in ts:
            pred = pred_fn(vals, t)
            tp = ((pred==1)&(y_binary==1)).sum()
            fp = ((pred==1)&(y_binary==0)).sum()
            fn = ((pred==0)&(y_binary==1)).sum()
            sens = tp/(tp+fn) if (tp+fn)>0 else 0
            prec = tp/(tp+fp) if (tp+fp)>0 else 0
            f1 = 2*sens*prec/(sens+prec) if (sens+prec)>0 else 0
            if f1>best_f1_v:
                best_f1_v=f1; best_t=float(t)

        print(f"  {name:>8}: 最佳阈值={best_t:.3f}, F1={best_f1_v:.3f}")

    # ── Part 3: 组合异常分数 ──
    print(f"\n{'─'*60}")
    print("【Part 3】组合异常分数 (Xconc Z-score + max|Z|)")
    print(f"{'─'*60}")

    xc_mean = np.mean(Xconc[y_binary==0])
    xc_std = np.std(Xconc[y_binary==0])
    xc_zscore = (Xconc - xc_mean) / max(xc_std, 1e-6)

    # 异常分数 = max(|Z13|,|Z18|,|Z21|) - Xconc z-score (负数Xconc → 高分)
    anomaly_score = max_abs_z - xc_zscore * 0.5  # 加权

    print(f"  异常分数范围: [{anomaly_score.min():.2f}, {anomaly_score.max():.2f}]")
    normal_scores = anomaly_score[y_binary==0]
    abnormal_scores = anomaly_score[y_binary==1]
    print(f"  正常组: {np.mean(normal_scores):.2f}±{np.std(normal_scores):.2f}")
    print(f"  异常组: {np.mean(abnormal_scores):.2f}±{np.std(abnormal_scores):.2f}")
    cohens_d = (np.mean(abnormal_scores)-np.mean(normal_scores))/max(np.std(normal_scores),1e-6)
    print(f"  异常vs正常 Cohen's d = {cohens_d:.2f}")

    # 最佳阈值
    thresholds = np.arange(anomaly_score.min(), anomaly_score.max(), 0.1)
    best_s_f1=0; best_s_t=None
    for t in thresholds:
        pred = (anomaly_score > t).astype(int)
        tp = ((pred==1)&(y_binary==1)).sum()
        fp = ((pred==1)&(y_binary==0)).sum()
        fn = ((pred==0)&(y_binary==1)).sum()
        sens = tp/(tp+fn) if (tp+fn)>0 else 0
        prec = tp/(tp+fp) if (tp+fp)>0 else 0
        f1 = 2*sens*prec/(sens+prec) if (sens+prec)>0 else 0
        if f1>best_s_f1:
            best_s_f1=f1; best_s_t=t

    print(f"  最佳阈值: {best_s_t:.1f}, F1={best_s_f1:.3f}")

    # ── Part 4: 与现有 OCSVM 和 RF 对比 ──
    print(f"\n{'─'*60}")
    print("【Part 4】与现有模型对比")
    print(f"{'─'*60}")

    from sklearn.ensemble import RandomForestClassifier
    from sklearn.svm import OneClassSVM
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import cross_val_predict, StratifiedKFold

    X_all = np.column_stack([Z13,Z18,Z21,ZX,Xconc])

    # RF
    rf = RandomForestClassifier(n_estimators=300, max_depth=10, class_weight="balanced", random_state=42)
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rf_pred = cross_val_predict(rf, X_all, y_binary, cv=skf)
    rf_sens = np.mean(rf_pred[y_binary==1]==1) if y_binary.sum()>0 else 0
    rf_spec = np.mean(rf_pred[y_binary==0]==0) if (y_binary==0).sum()>0 else 0

    # OCSVM
    scaler = StandardScaler()
    X_norm = X_all[y_binary==0]
    X_scaled = scaler.fit_transform(X_all)
    ocsvm = OneClassSVM(nu=0.1, kernel="rbf", gamma="scale")
    ocsvm.fit(scaler.transform(X_norm))
    oc_pred = (ocsvm.predict(X_scaled)==-1).astype(int)
    oc_sens = np.mean(oc_pred[y_binary==1]==1) if y_binary.sum()>0 else 0
    oc_spec = np.mean(oc_pred[y_binary==0]==0) if (y_binary==0).sum()>0 else 0

    # Best combination rule
    best_pred = ((Xconc < best_config['xc_t']) | (max_abs_z > best_config['mz_t'])).astype(int)
    comb_sens = np.mean(best_pred[y_binary==1]==1) if y_binary.sum()>0 else 0
    comb_spec = np.mean(best_pred[y_binary==0]==0) if (y_binary==0).sum()>0 else 0

    print(f"  {'方法':>20} | {'敏感度':>8} | {'特异性':>8}")
    print(f"  {'-'*45}")
    print(f"  {'加权RF':>20} | {rf_sens:>8.3f} | {rf_spec:>8.3f}")
    print(f"  {'One-Class SVM':>20} | {oc_sens:>8.3f} | {oc_spec:>8.3f}")
    print(f"  {'Xconc+|Z| OR规则':>20} | {comb_sens:>8.3f} | {comb_spec:>8.3f}")
    print(f"  {'组合异常分数':>20} | {'见Part 3':>8} |")

    # ── 保存结果 ──
    result = {
        "round": 21,
        "question": "Q4 combined threshold search",
        "n_women": n_total, "n_normal": n_norm, "n_abnormal": n_abn,
        "best_OR_rule": best_config,
        "best_AND_rule": best_and,
        "combined_anomaly_score": {
            "formula": "max(|Z13|,|Z18|,|Z21|) - Xconc_zscore * 0.5",
            "normal_mean_std": [float(np.mean(normal_scores)), float(np.std(normal_scores))],
            "abnormal_mean_std": [float(np.mean(abnormal_scores)), float(np.std(abnormal_scores))],
            "cohens_d": float(cohens_d),
            "best_threshold": float(best_s_t),
            "best_f1": float(best_s_f1),
        },
        "comparison_with_ml": {
            "weighted_rf": {"sensitivity": float(rf_sens), "specificity": float(rf_spec)},
            "one_class_svm": {"sensitivity": float(oc_sens), "specificity": float(oc_spec)},
            "best_OR_rule": {"sensitivity": float(comb_sens), "specificity": float(comb_spec),
                            "rule": f"Xconc < {best_config['xc_t']:.3f} OR max|Z| > {best_config['mz_t']:.1f}"},
        },
        "top_results": sorted(results, key=lambda x: -x["f1"])[:10],
    }

    out_path = OUT_DIR / "q4_combined_threshold_search.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, cls=NpEncoder)
    print(f"\n结果已保存: {out_path}")
    print(f"\nRound 21 组合阈值搜索完成 ✅")

if __name__ == "__main__":
    main()
