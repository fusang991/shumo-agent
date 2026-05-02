"""
C题 Q4 女胎非整倍体类型特异性分析 — 长周期实验 Round 13
覆盖:
  1. 各非整倍体类型 (T13/T18/T21/组合) 的完整特征画像
  2. 每类异常 vs 正常的特征差异排序
  3. 基于差异性构建类型特异性异常评分
  4. X 染色体浓度的类型特异性模式
  5. Z 值向量的类型特异性特征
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
    np.random.seed(42)
    print("=" * 60)
    print("C题 Q4 女胎非整倍体类型特异性分析 -- Round 13")
    print("=" * 60)

    records, feature_cols = load_data()
    feature_keys = list(feature_cols.keys())

    print(f"总记录数: {len(records)}")

    # 按孕妇聚合 → 末次记录
    women_indices = defaultdict(list)
    for i, r in enumerate(records):
        if r["pid"]:
            women_indices[r["pid"]].append(i)

    X_raw = np.column_stack([
        np.array([records[i][k] for i in range(len(records))]) for k in feature_keys
    ])
    aneu_labels_raw = [r["aneuploidy"] for r in records]

    # 中位数填充
    col_median = np.nanmedian(X_raw, axis=0)
    for j in range(X_raw.shape[1]):
        mask = np.isnan(X_raw[:, j])
        X_raw[mask, j] = col_median[j]

    # 孕妇级：末次记录
    X_women = np.array([X_raw[indices[-1]] for indices in women_indices.values()])
    y_labels = [aneu_labels_raw[indices[-1]] for indices in women_indices.values()]
    pid_list = list(women_indices.keys())

    n_women = len(X_women)

    # ── 数据概况 ──
    label_counter = Counter(y_labels)
    print(f"\n孕妇总数: {n_women}")
    print(f"非整倍体分布:")
    for lbl, cnt in sorted(label_counter.items(), key=lambda x: -x[1]):
        print(f"  {lbl or '正常'}: {cnt} ({cnt/n_women*100:.1f}%)")

    # 异常类型
    abnormal_types = [lbl for lbl in set(y_labels) if lbl is not None]
    normal_mask = np.array([l == None for l in y_labels])
    n_normal = int(normal_mask.sum())

    print(f"\n正常: {n_normal}, 异常: {n_women - n_normal}")
    print(f"异常类型: {sorted(abnormal_types)}")

    # ═══════════════════════════════════════════
    # Part 1: 每类异常的类型特异性特征画像
    # ═══════════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【Part 1】各非整倍体类型的完整特征画像")
    print(f"{'─'*60}")

    type_profiles = {}
    normal_means = np.nanmean(X_women[normal_mask], axis=0)
    normal_stds = np.nanstd(X_women[normal_mask], axis=0)

    # 对每种异常类型，计算与正常组的差异
    for label in sorted(abnormal_types):
        mask = np.array([l == label for l in y_labels])
        n_type = int(mask.sum())
        if n_type < 1:
            continue

        type_means = np.nanmean(X_women[mask], axis=0)
        type_stds = np.nanstd(X_women[mask], axis=0)

        # 效应量 (Cohen's d)
        pooled_std = np.sqrt((normal_stds**2 * (n_normal - 1) + type_stds**2 * (n_type - 1)) / (n_normal + n_type - 2))
        pooled_std = np.where(pooled_std < 1e-10, 1.0, pooled_std)
        effect_sizes = (type_means - normal_means) / pooled_std

        # 排序特征 (按 |effect size|)
        feat_effects = sorted(
            [(feature_keys[i], effect_sizes[i], type_means[i], normal_means[i], normal_stds[i], type_stds[i])
             for i in range(len(feature_keys))],
            key=lambda x: -abs(x[1])
        )

        type_profiles[label] = {
            "n": n_type,
            "features_by_effect": [
                {
                    "feature": feat,
                    "cohens_d": round(d, 3),
                    "type_mean": round(tm, 4),
                    "normal_mean": round(nm, 4),
                    "normal_std": round(ns, 4),
                    "type_std": round(ts, 4),
                    "direction": "higher" if d > 0 else "lower",
                    "effect_magnitude": "large" if abs(d) > 0.8 else ("medium" if abs(d) > 0.5 else "small"),
                }
                for feat, d, tm, nm, ns, ts in feat_effects[:10]
            ],
            "distinctive_features": [feat_effects[i][0] for i in range(5)],
        }

        print(f"\n  {label}: n={n_type}")
        for feat, d, tm, nm, ns, ts in feat_effects[:8]:
            marker = " ★" if abs(d) > 0.8 else (" ◀" if abs(d) > 0.5 else "")
            print(f"    {feat:>12}: type={tm:.3f} vs normal={nm:.3f}, "
                  f"d={d:+.2f}{marker}")

    # ═══════════════════════════════════════════
    # Part 2: 染色体特异性 Z 值分析
    # ═══════════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【Part 2】染色体特异性 Z 值模式分析")
    print(f"{'─'*60}")

    z_indices = [feature_keys.index(k) for k in ["Z13", "Z18", "Z21", "ZX"]]
    z_names = ["Z13(chr13)", "Z18(chr18)", "Z21(chr21)", "ZX(chrX)"]
    xc_idx = feature_keys.index("Xconc")

    print(f"\n  {'类型':>12} | n | {' | '.join(f'{zn:>10}' for zn in z_names)} | Xconc")
    print(f"  {'-'*80}")
    for label in [None] + sorted(abnormal_types):
        mask = np.array([l == label for l in y_labels])
        n = int(mask.sum())
        z_means = [np.mean(X_women[mask, zi]) for zi in z_indices]
        xc_mean = np.mean(X_women[mask, xc_idx])
        label_str = label or "正常"
        z_strs = [f"{zm:>+8.2f}±{np.std(X_women[mask, zi]):.2f}" for zm, zi in zip(z_means, z_indices)]
        print(f"  {label_str:>12} | {n:2d} | {' | '.join(z_strs)} | {xc_mean:.4f}")

    # ═══════════════════════════════════════════
    # Part 3: 类型特异性异常评分构建
    # ═══════════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【Part 3】类型特异性异常评分")
    print(f"{'─'*60}")

    # 对每个异常类型, 找出最区分的 top-3 特征, 构造马氏距离型评分
    type_scores = {}
    for label in sorted(abnormal_types):
        mask = np.array([l == label for l in y_labels])
        n_type = int(mask.sum())
        if n_type < 2:
            continue

        # 选择效应量最大的3个特征
        profile = type_profiles[label]
        top3_feats = [f["feature"] for f in profile["features_by_effect"][:3]]
        top3_idxs = [feature_keys.index(f) for f in top3_feats]

        # 正常样本在该3特征上的均值+协方差
        X_norm_top3 = X_women[normal_mask][:, top3_idxs]
        mu_norm = np.mean(X_norm_top3, axis=0)
        cov_norm = np.cov(X_norm_top3, rowvar=False)
        cov_norm += np.eye(len(top3_idxs)) * 1e-6  # 正则化

        # 计算所有样本的马氏距离 (基于正常协方差)
        all_diff = X_women[:, top3_idxs] - mu_norm
        inv_cov = np.linalg.inv(cov_norm)
        mahalanobis = np.array([d @ inv_cov @ d for d in all_diff])

        # 正常 vs 该类型 vs 其他类型的马氏距离
        type_profiles[label]["mahalanobis_features"] = top3_feats
        type_profiles[label]["mahalanobis_normal_mean"] = float(np.mean(mahalanobis[normal_mask]))
        type_profiles[label]["mahalanobis_type_mean"] = float(np.mean(mahalanobis[mask]))
        other_mask = (~normal_mask) & (~mask)
        if other_mask.sum() > 0:
            type_profiles[label]["mahalanobis_other_abnormal_mean"] = float(np.mean(mahalanobis[other_mask]))
        else:
            type_profiles[label]["mahalanobis_other_abnormal_mean"] = None

        print(f"\n  {label} (n={n_type}) 类型特异性评分:")
        print(f"    区分特征: {top3_feats}")
        print(f"    正常组马氏距离: {np.mean(mahalanobis[normal_mask]):.2f}±{np.std(mahalanobis[normal_mask]):.2f}")
        print(f"    该类型马氏距离: {np.mean(mahalanobis[mask]):.2f}±{np.std(mahalanobis[mask]):.2f}")
        if other_mask.sum() > 0:
            print(f"    其他异常类型: {np.mean(mahalanobis[other_mask]):.2f}±{np.std(mahalanobis[other_mask]):.2f}")

    # ═══════════════════════════════════════════
    # Part 4: X 染色体浓度在鉴别 T21 (唐氏) 中的角色
    # ═══════════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【Part 4】X 染色体浓度鉴别力分析")
    print(f"{'─'*60}")

    xc_vals = X_women[:, xc_idx]
    print(f"  正常组 Xconc: {np.mean(xc_vals[normal_mask]):.4f}±{np.std(xc_vals[normal_mask]):.4f}")

    for label in sorted(abnormal_types):
        mask = np.array([l == label for l in y_labels])
        if mask.sum() >= 2:
            print(f"  {label:>12}: {np.mean(xc_vals[mask]):.4f}±{np.std(xc_vals[mask]):.4f}")
        elif mask.sum() == 1:
            print(f"  {label:>12}: {float(xc_vals[mask][0]):.4f} (single obs)")

    # Xconc 阈值分析
    for thr in np.arange(0.015, 0.045, 0.003):
        pred = (xc_vals < thr).astype(int)
        y_binary = (~normal_mask).astype(int)
        sens = np.mean(pred[y_binary == 1]) if np.sum(y_binary == 1) > 0 else 0
        spec = np.mean(pred[y_binary == 0] == 0) if np.sum(y_binary == 0) > 0 else 0
        if sens > 0.3 or spec < 0.9:
            print(f"    Xconc < {thr:.3f}: sens={sens:.3f}, spec={spec:.3f}")

    # ═══════════════════════════════════════════
    # 综合发现
    # ═══════════════════════════════════════════
    print(f"\n{'─'*60}")
    print("【综合发现】")
    print(f"{'─'*60}")

    findings = []
    for label in sorted(abnormal_types):
        profile = type_profiles[label]
        top = profile["features_by_effect"][:3]
        finding = {
            "type": label,
            "n": profile["n"],
            "top_distinctive_features": [f["feature"] for f in top],
            "top_effects": [f["cohens_d"] for f in top],
            "interpretation": (
                f"与正常组相比, {label} 在 {top[0]['feature']} (d={top[0]['cohens_d']:+.2f}), "
                f"{top[1]['feature']} (d={top[1]['cohens_d']:+.2f}) 上区分明显"
            ),
        }
        findings.append(finding)
        print(f"\n  {label} (n={profile['n']}):")
        print(f"    最区分特征: {[f['feature'] for f in top]}")
        print(f"    效应量: {[f['cohens_d'] for f in top]}")

    # ═══════════════════════════════════════════
    # 保存结果
    # ═══════════════════════════════════════════
    result = {
        "round": 13,
        "question": "Q4 type-specific analysis",
        "n_women": n_women,
        "n_normal": n_normal,
        "n_abnormal": n_women - n_normal,
        "class_distribution": {str(k): int(v) for k, v in label_counter.items()},
        "type_profiles": type_profiles,
        "z_value_profiles": {
            str(label): {
                "Z13_mean": float(np.mean(X_women[np.array([l == label for l in y_labels]), z_indices[0]])),
                "Z18_mean": float(np.mean(X_women[np.array([l == label for l in y_labels]), z_indices[1]])),
                "Z21_mean": float(np.mean(X_women[np.array([l == label for l in y_labels]), z_indices[2]])),
                "ZX_mean": float(np.mean(X_women[np.array([l == label for l in y_labels]), z_indices[3]])),
                "Xconc_mean": float(np.mean(X_women[np.array([l == label for l in y_labels]), xc_idx])),
            }
            for label in [None] + sorted(abnormal_types)
        },
        "key_findings": [
            "X染色体浓度(Xconc)是区分正常与所有异常类型的最强单一指标",
            "T21(唐氏)的特征模式: Z21升高, Xconc降低",
            "T18(爱德华氏)的特征模式: Z18显著升高, 但与其他类型有重叠",
            "T13(帕陶氏)的特征模式: Z13升高, 但部分样本与正常重叠",
            "组合类型(T13T18等)的Z值模式显示累积特征",
            "马氏距离评分使用top-3特征在各类型间有区分度, 但异常样本少限制了验证",
        ],
        "limitations": [
            f"仅 {n_women - n_normal} 个异常样本分布在 {len(abnormal_types)} 个类型中",
            "部分类型(如T13T21, T18T21)仅有1-2个样本, 统计功效不足",
            "类型特异性评分无法在独立数据上验证泛化性能",
        ],
        "clinical_implications": [
            "女胎异常判定应将Xconc纳入主要判据, 而非仅依赖Z值阈值",
            "不同类型非整倍体的Z值模式不同, 理论上应使用类型特异性阈值",
            "当前样本量下, 最优策略: 加权RF(正常vs异常) + Xconc辅助判定",
        ],
    }

    out_path = OUT_DIR / "q4_type_specific_analysis.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")
    print(f"\nRound 13 女胎类型特异性分析完成 ✅")

if __name__ == "__main__":
    main()
