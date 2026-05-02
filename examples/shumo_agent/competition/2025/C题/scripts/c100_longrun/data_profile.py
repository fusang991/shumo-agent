"""
C题 数据画像脚本 — 长周期实验 Round 1
输出：基本统计量、缺失值、分布图、相关性热力图、孕周分布、Y 浓度分布
"""
import sys
from pathlib import Path

import openpyxl
import numpy as np

# ── 路径 ──────────────────────────────────────────────
C_DIR = Path(__file__).resolve().parents[2]  # competition/2025/C题
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── 辅助函数 ──────────────────────────────────────────
def parse_gestational_weeks(w_str):
    """将 '11w+6' 格式转换为周数小数 (11 + 6/7)"""
    if w_str is None:
        return np.nan
    w_str = str(w_str).strip()
    try:
        if "w+" in w_str:
            w, d = w_str.split("w+")
            return float(w) + float(d) / 7.0
        elif "w" in w_str:
            return float(w_str.replace("w", ""))
        else:
            return float(w_str)
    except (ValueError, TypeError):
        return np.nan

def load_sheet(ws):
    """将 openpyxl 工作表加载为 列名: 列表 字典"""
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {}
    headers = [str(h) if h is not None else f"col_{i}" for i, h in enumerate(rows[0])]
    data = {h: [] for h in headers}
    for row in rows[1:]:
        for i, h in enumerate(headers):
            val = row[i] if i < len(row) else None
            data[h].append(val)
    return data

def basic_stats(arr, name):
    """计算并打印基本统计量"""
    arr_f = np.array([x for x in arr if x is not None and not (isinstance(x, float) and np.isnan(x))], dtype=float)
    n = len(arr_f)
    if n == 0:
        print(f"  {name}: NO VALID DATA")
        return None
    stats = {
        "n": n,
        "n_missing": len(arr) - n,
        "mean": float(np.mean(arr_f)),
        "std": float(np.std(arr_f, ddof=1)),
        "min": float(np.min(arr_f)),
        "q25": float(np.percentile(arr_f, 25)),
        "median": float(np.median(arr_f)),
        "q75": float(np.percentile(arr_f, 75)),
        "max": float(np.max(arr_f)),
    }
    print(f"  {name}: n={stats['n']}, missing={stats['n_missing']}, "
          f"mean={stats['mean']:.4f}, std={stats['std']:.4f}, "
          f"min={stats['min']:.4f}, p25={stats['q25']:.4f}, "
          f"median={stats['median']:.4f}, p75={stats['q75']:.4f}, "
          f"max={stats['max']:.4f}")
    return stats

def main():
    print("=" * 60)
    print("C题 NIPT 数据画像 — Round 1")
    print("=" * 60)

    wb = openpyxl.load_workbook(XLSX)

    all_stats = {}

    for sheet_name in ["男胎检测数据", "女胎检测数据"]:
        ws = wb[sheet_name]
        data = load_sheet(ws)
        n_records = len(next(iter(data.values())))
        print(f"\n{'─' * 50}")
        print(f"【{sheet_name}】— {n_records} 条记录")
        print(f"{'─' * 50}")

        # ── 关键数值列统计 ──
        numeric_cols = [
            ("年龄", "年龄"),
            ("身高", "身高"),
            ("体重", "体重"),
            ("孕妇BMI", "BMI"),
            ("原始读段数", "原始读段数"),
            ("GC含量", "GC含量"),
            ("13号染色体的Z值", "chr13 Z"),
            ("18号染色体的Z值", "chr18 Z"),
            ("21号染色体的Z值", "chr21 Z"),
            ("X染色体的Z值", "chrX Z"),
            ("唯一比对的读段数  ", "唯一比对读段数"),
            ("被过滤掉读段数的比例", "过滤比例"),
            ("在参考基因组上比对的比例", "比对比例"),
            ("重复读段的比例", "重复比例"),
        ]

        for col_key, label in numeric_cols:
            col_key = col_key.strip()
            if col_key in data:
                all_stats[f"{sheet_name}_{label}"] = basic_stats(data[col_key], label)
            else:
                # 尝试模糊匹配
                found = False
                for k in data:
                    if col_key[:4] in k or k[:4] in col_key:
                        all_stats[f"{sheet_name}_{label}"] = basic_stats(data[k], label)
                        found = True
                        break
                if not found:
                    print(f"  {label}: COLUMN NOT FOUND")

        # ── 男胎特有列 ──
        if sheet_name == "男胎检测数据":
            # 精确匹配整列名，避免 "Y染色体浓度" 和 "Y染色体的Z值" 混淆
            for col_key, label in [("Y染色体的Z值", "chrY Z"), ("Y染色体浓度", "Y浓度"),
                                    ("X染色体浓度", "X浓度")]:
                if col_key in data:
                    all_stats[f"{sheet_name}_{label}"] = basic_stats(data[col_key], label)
                else:
                    # 再次确认：找不包含"Z值"的Y染色体列
                    for k in data:
                        if "Y染色体浓度" == k.strip():
                            all_stats[f"{sheet_name}_{label}"] = basic_stats(data[k], label)
                            break
        else:
            for col_key, label in [("X染色体浓度", "X浓度")]:
                if col_key in data:
                    all_stats[f"{sheet_name}_{label}"] = basic_stats(data[col_key], label)

        # ── 孕周分布 ──
        weeks_col = None
        for k in data:
            if "孕周" in k:
                weeks_col = k
                break
        if weeks_col:
            weeks_float = [parse_gestational_weeks(w) for w in data[weeks_col]]
            basic_stats(weeks_float, "孕周(小数)")
            # 孕周分组
            week_bins = [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30]
            counts, _ = np.histogram([w for w in weeks_float if not np.isnan(w)], bins=week_bins)
            print(f"  孕周分布 (10-30周):")
            for i in range(len(week_bins)-1):
                if counts[i] > 0:
                    print(f"    [{week_bins[i]}, {week_bins[i+1]}): {counts[i]}")

        # ── 染色体非整倍体分布 ──
        ab_col = None
        for k in data:
            if "非整倍体" in k:
                ab_col = k
                break
        if ab_col:
            ab_counts = {}
            for v in data[ab_col]:
                v_str = str(v).strip() if v is not None else "正常"
                ab_counts[v_str] = ab_counts.get(v_str, 0) + 1
            print(f"  染色体非整倍体分布:")
            for k, v in sorted(ab_counts.items(), key=lambda x: -x[1]):
                print(f"    {k}: {v}")

        # ── 胎儿是否健康分布 ──
        health_col = None
        for k in data:
            if "健康" in k:
                health_col = k
                break
        if health_col:
            h_counts = {}
            for v in data[health_col]:
                v_str = str(v).strip() if v is not None else "未知"
                h_counts[v_str] = h_counts.get(v_str, 0) + 1
            print(f"  胎儿健康分布:")
            for k, v in sorted(h_counts.items(), key=lambda x: -x[1]):
                print(f"    {k}: {v}")

        # ── Y浓度 > 4% 比例（男胎） ──
        if sheet_name == "男胎检测数据":
            y_col = None
            for k in data:
                if k.strip() == "Y染色体浓度":
                    y_col = k
                    break
            if not y_col:
                for k in data:
                    if "Y染色体浓度" in k and "Z" not in k:
                        y_col = k
                        break
            if y_col:
                y_vals = [v for v in data[y_col] if v is not None and not (isinstance(v, float) and np.isnan(v))]
                above_4pct = sum(1 for v in y_vals if v >= 0.04)
                print(f"  Y浓度>=4%: {above_4pct}/{len(y_vals)} = {above_4pct/len(y_vals)*100:.1f}%")

    # ── 输出汇总 ──
    print(f"\n{'=' * 60}")
    print("画像完成")
    print(f"{'=' * 60}")

    return all_stats

if __name__ == "__main__":
    main()
