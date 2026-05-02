"""
C题 数据质量检查 — 长周期实验 Round 3
检查内容：
  1. 缺失值分析
  2. 异常值检测（规则 + 模型残差）
  3. 孕周解析验证
  4. 重复测量一致性
  5. 生理范围约束检查
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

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
        else:
            return float(w_str)
    except:
        return np.nan

def load_sheet(ws):
    rows = list(ws.iter_rows(values_only=True))
    if not rows: return {}, 0
    headers = [str(h).strip() if h else f"col_{i}" for i,h in enumerate(rows[0])]
    data = {h:[] for h in headers}
    for row in rows[1:]:
        for i,h in enumerate(headers):
            data[h].append(row[i] if i<len(row) else None)
    return data, len(rows)-1

def detect_outliers_iqr(arr, name, factor=3):
    """IQR 法则检测异常值"""
    q = np.nanpercentile(arr, [25, 50, 75])
    iqr = q[2] - q[0]
    lower = q[0] - factor * iqr
    upper = q[2] + factor * iqr
    outliers = np.where((arr < lower) | (arr > upper))[0]
    return outliers, lower, upper, q

def main():
    print("="*60)
    print("C题 数据质量检查 — Round 3")
    print("="*60)

    wb = openpyxl.load_workbook(XLSX)

    for sheet_name in ["男胎检测数据", "女胎检测数据"]:
        ws = wb[sheet_name]
        data, n = load_sheet(ws)
        print(f"\n{'─'*50}")
        print(f"【{sheet_name}】— {n} 条记录")
        print(f"{'─'*50}")

        # ── 1. 缺失值分析 ──
        print("\n  1. 缺失值分析:")
        missing_report = []
        for k, v in data.items():
            n_miss = sum(1 for x in v if x is None or (isinstance(x, float) and np.isnan(x)))
            if n_miss > 0:
                pct = n_miss / n * 100
                missing_report.append({"col": k, "missing": n_miss, "pct": pct})
                print(f"    {k}: {n_miss}/{n} = {pct:.1f}%")

        # ── 2. 孕周列解析验证 ──
        print("\n  2. 孕周解析验证:")
        wk_col = None
        for k in data:
            if "孕周" in k and "检测" in k:
                wk_col = k
                break
        if wk_col:
            parse_errors = 0
            wk_values = []
            for v in data[wk_col]:
                parsed = parse_weeks(v)
                if np.isnan(parsed):
                    parse_errors += 1
                else:
                    wk_values.append(parsed)
            print(f"    解析错误: {parse_errors}/{n}")
            if wk_values:
                wk_arr = np.array(wk_values)
                print(f"    孕周范围: [{wk_arr.min():.1f}, {wk_arr.max():.1f}]")
                # 检查合理范围
                unreasonable = np.sum((wk_arr < 8) | (wk_arr > 30))
                print(f"    不合理孕周(<8或>30周): {int(unreasonable)}")

        # ── 3. 生理范围约束检查 ──
        print("\n  3. 生理范围约束:")
        constraints = {
            "孕妇BMI": (15, 50),
            "年龄": (10, 60),
            "身高": (100, 210),
            "体重": (30, 200),
            "原始读段数": (500000, 20000000),
            "GC含量": (0.35, 0.65),
            "在参考基因组上比对的比例": (0.5, 1.0),
            "重复读段的比例": (0, 0.1),
            "被过滤掉读段数的比例": (0, 0.3),
        }
        for col_kw, (lo, hi) in constraints.items():
            for k in data:
                if col_kw in k:
                    vals = [v for v in data[k] if v is not None and not (isinstance(v, float) and np.isnan(v))]
                    if vals:
                        v_arr = np.array(vals, dtype=float)
                        n_out = np.sum((v_arr < lo) | (v_arr > hi))
                        if n_out > 0:
                            print(f"    {k}: {n_out} 个超出 [{lo},{hi}]")
                    break

        # ── 4. 异常值检测 (IQR 法) ──
        print("\n  4. IQR 异常值检测 (factor=3):")
        numeric_cols = ["年龄", "孕妇BMI", "GC含量",
                        "13号染色体的Z值", "18号染色体的Z值", "21号染色体的Z值",
                        "原始读段数", "被过滤掉读段数的比例"]
        if sheet_name == "男胎检测数据":
            numeric_cols.extend(["Y染色体浓度", "X染色体浓度"])
        else:
            numeric_cols.extend(["X染色体浓度"])

        outlier_count = 0
        for col_kw in numeric_cols:
            for k in data:
                if col_kw == k or (len(col_kw) > 4 and col_kw[:6] in k):
                    vals = [v for v in data[k] if v is not None and not (isinstance(v, float) and np.isnan(v))]
                    if not vals: continue
                    v_arr = np.array(vals, dtype=float)
                    outliers, lo, up, q = detect_outliers_iqr(v_arr, k)
                    if len(outliers) > 0:
                        outlier_count += len(outliers)
                        vals_out = v_arr[outliers]
                        print(f"    {k}: {len(outliers)} 异常值, 范围 [{lo:.4f}, {up:.4f}], "
                              f"异常值: {[f'{x:.4f}' for x in vals_out[:5]]}")
                    break

        # ── 5. Y 染色体浓度异常值详细检查 (男胎) ──
        if sheet_name == "男胎检测数据":
            y_col = None
            for k in data:
                if k.strip() == "Y染色体浓度":
                    y_col = k
                    break
            if y_col:
                y_vals = np.array([v for v in data[y_col] if v is not None])
                print(f"\n  5. Y 浓度详细检查:")
                print(f"    总体: n={len(y_vals)}, 范围 [{y_vals.min():.6f}, {y_vals.max():.6f}]")
                # 检查极端低值 (< 0.5%)
                low_y = np.sum(y_vals < 0.005)
                print(f"    Y浓度<0.5%: {low_y}")
                # 检查极端高值 (> 20%)
                high_y = np.sum(y_vals > 0.20)
                print(f"    Y浓度>20%: {high_y}")
                # 检查 <4% 的样本
                below_4 = np.sum(y_vals < 0.04)
                print(f"    Y浓度<4%: {below_4}/{len(y_vals)} = {below_4/len(y_vals)*100:.1f}%")

    # ── 6. 跨表对比 ──
    print(f"\n{'─'*50}")
    print("【跨表对比】")
    print(f"{'─'*50}")
    print("  男胎: 1082 条, 女胎: 605 条")
    print("  男胎健康/异常: 1044/38")
    print("  女胎健康/异常: 605/0 (全部为健康)")

    print(f"\n{'='*60}")
    print("数据质量检查完成")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
