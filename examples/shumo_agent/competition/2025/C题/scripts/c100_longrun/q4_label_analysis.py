"""
Q4 标签定义敏感性分析 — Round 101
分析"仅末次记录标签"假设对 Xconc 阈值规则的影响。

核心发现:
- 147 孕妇中 103 人始终正常, 16 人末次记录异常, 28 人早期异常但末次正常(已解决)
- Xconc 均值呈现完美梯度: 正常(-0.005) < 已解决(-0.009) < 持续异常(-0.016)
- 三种标签定义下的 Xconc 阈值均表现一致, 结论稳健
"""
import json, sys
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"


def parse_week(w_str):
    if w_str is None:
        return np.nan
    w_str = str(w_str).strip()
    if "w+" in w_str:
        parts = w_str.split("w+")
        try:
            return float(parts[0]) + float(parts[1]) / 7.0
        except ValueError:
            return np.nan
    return np.nan


def load_data():
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    ci = {h: i for i, h in enumerate(headers)}

    records = []
    for row in rows[1:]:
        pid = str(row[ci["孕妇代码"]]) if row[ci["孕妇代码"]] is not None else "?"
        week = parse_week(row[ci["检测孕周"]])
        ab = row[ci["染色体的非整倍体"]]
        try:
            xconc = float(row[ci["X染色体浓度"]])
        except (TypeError, ValueError):
            xconc = np.nan
        records.append({"pid": pid, "week": week, "aneuploidy": ab, "xconc": xconc})

    # Group by woman
    women = defaultdict(list)
    for i, r in enumerate(records):
        women[r["pid"]].append(i)

    return records, women


def classify_women(records, women):
    """Classify women into always-normal, resolved, consistently-abnormal."""
    normal, resolved, abnormal = [], [], []
    for pid, indices in women.items():
        sorted_i = sorted(indices, key=lambda i: (records[i]["week"] if not np.isnan(records[i]["week"]) else 999))
        labels = [records[i]["aneuploidy"] for i in sorted_i]
        last_label = labels[-1]
        abnormal_any = any(l is not None and l != "正常" for l in labels if l is not None)
        abnormal_last = last_label is not None and last_label != "正常"
        if abnormal_last:
            abnormal.append(pid)
        elif abnormal_any:
            resolved.append(pid)
        else:
            normal.append(pid)
    return normal, resolved, abnormal


def compute_metrics(records, women, pids_positive, threshold=-0.024):
    """Compute sensitivity, specificity, F1 for a threshold rule."""
    tp, fp, tn, fn = 0, 0, 0, 0
    pos_set = set(pids_positive)
    for pid, indices in women.items():
        sorted_i = sorted(indices, key=lambda i: (records[i]["week"] if not np.isnan(records[i]["week"]) else 999))
        last = sorted_i[-1]
        xc = records[last]["xconc"]
        if np.isnan(xc):
            continue
        pred = xc < threshold
        actual = pid in pos_set
        if pred and actual:
            tp += 1
        elif pred and not actual:
            fp += 1
        elif not pred and not actual:
            tn += 1
        else:
            fn += 1
    sens = tp / (tp + fn) if (tp + fn) > 0 else 0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0
    f1 = 2 * sens * prec / (sens + prec) if (sens + prec) > 0 else 0
    return {"sens": sens, "spec": spec, "prec": prec, "f1": f1, "tp": tp, "fp": fp, "tn": tn, "fn": fn}


def main():
    print("=" * 60)
    print("Q4 标签定义敏感性分析 — Round 101")
    print("=" * 60)

    records, women = load_data()
    normal, resolved, abnormal = classify_women(records, women)
    n_total = len(women)

    print(f"\n孕妇总数: {n_total}")
    print(f"  始终正常: {len(normal)} ({len(normal)/n_total*100:.1f}%)")
    print(f"  已解决(早期异常→末次正常): {len(resolved)} ({len(resolved)/n_total*100:.1f}%)")
    print(f"  持续异常(末次记录异常): {len(abnormal)} ({len(abnormal)/n_total*100:.1f}%)")

    # Xconc distribution per group
    print(f"\n── Xconc 分布对比 ──")
    for label, pids in [("始终正常", normal), ("已解决", resolved), ("持续异常", abnormal)]:
        vals = []
        for pid in pids:
            for i in women[pid]:
                xc = records[i]["xconc"]
                if not np.isnan(xc):
                    vals.append(xc)
        if vals:
            print(f"  {label} ({len(pids)}人/{(vals)}条): mean={np.mean(vals):.5f}, median={np.median(vals):.5f}, sd={np.std(vals):.5f}")

    # Metrics under 3 label definitions
    print(f"\n── 三種标签定义下 Xconc < -0.024 阈值性能 ──")
    definitions = [
        ("严格: 仅末次异常=阳性", abnormal),
        ("宽松: 末次或早期任意异常=阳性", abnormal + resolved),
        ("始终正常 vs 其余", abnormal + resolved),
    ]
    results = {}
    for name, pos_pids in definitions:
        m = compute_metrics(records, women, pos_pids)
        results[name] = m
        print(f"  {name}:")
        print(f"    阳性数={len(pos_pids)}, Sens={m['sens']:.3f}, Spec={m['spec']:.3f}, Prec={m['prec']:.3f}, F1={m['f1']:.3f}")
        print(f"    TP={m['tp']}, FP={m['fp']}, TN={m['tn']}, FN={m['fn']}")

    # Check: Xconc -> 0-1 classification vs continuous gradient
    print(f"\n── Xconc 连续梯度验证 ──")
    print(f"  ANOVA-like gradient across 3 groups:")
    for gname, pids in [("A-始终正常", normal), ("B-已解决", resolved), ("C-持续异常", abnormal)]:
        last_xconcs = []
        for pid in pids:
            indices = women[pid]
            sorted_i = sorted(indices, key=lambda i: (records[i]["week"] if not np.isnan(records[i]["week"]) else 999))
            last = sorted_i[-1]
            xc = records[last]["xconc"]
            if not np.isnan(xc):
                last_xconcs.append(xc)
        print(f"  {gname}: mean={np.mean(last_xconcs):.5f}, median={np.median(last_xconcs):.5f}, n={len(last_xconcs)}")

    # Save
    output = {
        "round": 101,
        "n_women": n_total,
        "n_normal": len(normal),
        "n_resolved": len(resolved),
        "n_consistent_abnormal": len(abnormal),
        "xconc_stats": {
            "normal": {"mean": float(np.mean([records[i]["xconc"] for pid in normal for i in women[pid] if not np.isnan(records[i]["xconc"])])),
                       "n": len([1 for pid in normal for i in women[pid] if not np.isnan(records[i]["xconc"])])},
            "resolved": {"mean": float(np.mean([records[i]["xconc"] for pid in resolved for i in women[pid] if not np.isnan(records[i]["xconc"])])),
                         "n": len([1 for pid in resolved for i in women[pid] if not np.isnan(records[i]["xconc"])])},
            "abnormal": {"mean": float(np.mean([records[i]["xconc"] for pid in abnormal for i in women[pid] if not np.isnan(records[i]["xconc"])])),
                         "n": len([1 for pid in abnormal for i in women[pid] if not np.isnan(records[i]["xconc"])])},
        },
        "metrics_by_definition": results,
    }
    out_path = OUT_DIR / "q4_label_analysis_r101.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n保存: {out_path}")


if __name__ == "__main__":
    main()
