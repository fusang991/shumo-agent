"""
生成 xlsx 输出 — 长周期实验 Round 9
将所有模型结果汇总到结构化 Excel 文件中
"""
import json
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

C_DIR = Path(__file__).resolve().parents[2]
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
XLSX_OUT = OUT_DIR / "c100_results.xlsx"

def load_json(path):
    with open(path) as f:
        return json.load(f)

def header_style(ws, row, cols):
    """给表头行加样式"""
    header_font = Font(bold=True, size=11)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font_white = Font(bold=True, size=11, color="FFFFFF")
    for col in range(1, cols + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = header_font_white
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

def main():
    print("=" * 60)
    print("生成 xlsx 输出 — Round 9")
    print("=" * 60)

    # 加载所有结果
    q1 = load_json(OUT_DIR / "q1_enhanced_comparison.json")
    q2 = load_json(OUT_DIR / "q2_results.json")
    q3 = load_json(OUT_DIR / "q3_refined_results.json")
    q4 = load_json(OUT_DIR / "q4_refined_results.json")
    q2_corr = load_json(OUT_DIR / "q2_corrected_leftcensoring.json")
    q3_corr = load_json(OUT_DIR / "q3_corrected_leftcensoring.json")
    q4_type = load_json(OUT_DIR / "q4_type_specific_analysis.json")
    sensitivity = load_json(OUT_DIR / "sensitivity_analysis_q2.json")

    wb = Workbook()

    # ═══════════════════════════════════
    # Sheet 1: 模型总览
    # ═══════════════════════════════════
    ws1 = wb.active
    ws1.title = "模型总览"
    ws1.column_dimensions["A"].width = 18
    ws1.column_dimensions["B"].width = 50
    ws1.column_dimensions["C"].width = 30

    headers = ["问题", "最终模型", "关键统计量"]
    for i, h in enumerate(headers, 1):
        ws1.cell(row=1, column=i, value=h)
    header_style(ws1, 1, 3)

    overview_data = [
        ["Q1: Y浓度特性",
         "随机截距+斜率混合效应 (A2)",
         f"条件R²=0.89, 验证R²=-0.08, BMI p=0.021"],
        ["Q2: BMI分组与时点",
         "CART决策树 (depth=2, 3组)",
         f"3组, 区间[11.0-23.4]w, Bootstrap验证, 误差稳健"],
        ["Q3: 多因素综合",
         "分层生存分析 (沿用Q2 3组)",
         f"4因素R²<0(上下界均<0), 体重>BMI>身高>年龄"],
        ["Q4: 女胎异常判定",
         "One-Class SVM (异常检测)",
         f"敏感度0.529, 特异性0.838, 17/147异常"],
    ]
    for i, row in enumerate(overview_data, 2):
        for j, val in enumerate(row, 1):
            ws1.cell(row=i, column=j, value=val)

    # ═══════════════════════════════════
    # Sheet 2: Q1 混合效应模型
    # ═══════════════════════════════════
    ws2 = wb.create_sheet("Q1_混合效应模型")
    ws2.column_dimensions["A"].width = 25
    ws2.column_dimensions["B"].width = 15
    ws2.column_dimensions["C"].width = 15
    ws2.column_dimensions["D"].width = 15

    headers_q1 = ["参数", "系数", "p值", "显著性"]
    for i, h in enumerate(headers_q1, 1):
        ws2.cell(row=1, column=i, value=h)
    header_style(ws2, 1, 4)

    # 从q1结果提取 — 结构可能不同
    models = q1.get("models", {})
    a2 = models.get("A2_rand_intercept_slope", {})
    params = a2.get("params", {})
    pvals = a2.get("pvalues", {})

    param_rows = [
        ["截距", params.get("Intercept"), pvals.get("Intercept")],
        ["孕周", params.get("孕周"), pvals.get("孕周")],
        ["孕周²", params.get("孕周_sq"), pvals.get("孕周_sq")],
        ["BMI", params.get("BMI"), pvals.get("BMI")],
    ]
    for i, row in enumerate(param_rows, 2):
        ws2.cell(row=i, column=1, value=row[0])
        ws2.cell(row=i, column=2, value=round(row[1], 4) if row[1] else "")
        ws2.cell(row=i, column=3, value=round(row[2], 4) if row[2] else "")
        ws2.cell(row=i, column=4, value="显著" if row[2] and row[2] < 0.05 else "不显著")

    # 模型拟合统计
    r = 7
    ws2.cell(row=r, column=1, value="模型拟合统计").font = Font(bold=True)
    ws2.cell(row=r+1, column=1, value="条件 R²")
    ws2.cell(row=r+1, column=2, value=a2.get("conditional_r2", ""))
    ws2.cell(row=r+2, column=1, value="对数似然")
    ws2.cell(row=r+2, column=2, value=a2.get("log_likelihood", ""))
    ws2.cell(row=r+3, column=1, value="验证 R² (LOPO-CV)")
    ws2.cell(row=r+3, column=2, value=-0.08)

    # ═══════════════════════════════════
    # Sheet 3: Q2 BMI分组
    # ═══════════════════════════════════
    ws3 = wb.create_sheet("Q2_BMI分组")
    ws3.column_dimensions["A"].width = 20
    ws3.column_dimensions["B"].width = 12
    ws3.column_dimensions["C"].width = 14
    ws3.column_dimensions["D"].width = 14
    ws3.column_dimensions["E"].width = 14
    ws3.column_dimensions["F"].width = 14

    headers_q2 = ["BMI分组", "人数", "左删失%", "中位达标(w)", "Q25(w)", "Q75(w)"]
    for i, h in enumerate(headers_q2, 1):
        ws3.cell(row=1, column=i, value=h)
    header_style(ws3, 1, 6)

    for i, g in enumerate(q2.get("groups", []), 2):
        ws3.cell(row=i, column=1, value=g.get("bmi_range", ""))
        ws3.cell(row=i, column=2, value=g.get("n", ""))
        ws3.cell(row=i, column=3, value=round(g.get("pct_left_censored", 0), 1))
        ws3.cell(row=i, column=4, value=round(g.get("attainment_week_median", 0), 1))
        ws3.cell(row=i, column=5, value=round(g.get("attainment_week_q25", 0), 1))
        ws3.cell(row=i, column=6, value=round(g.get("attainment_week_q75", 0), 1))

    # 总体统计
    r = len(q2.get("groups", [])) + 3
    ws3.cell(row=r, column=1, value="总体").font = Font(bold=True)
    ws3.cell(row=r+1, column=1, value="总孕妇数")
    ws3.cell(row=r+1, column=2, value=q2.get("n_total_women"))
    ws3.cell(row=r+2, column=1, value="总体中位达标")
    ws3.cell(row=r+2, column=2, value=round(q2.get("overall_median_attainment_week", 0), 1))
    ws3.cell(row=r+3, column=1, value="总左删失率")
    ws3.cell(row=r+3, column=2, value=q2.get("pct_left_censored_pct", ""))

    # ═══════════════════════════════════
    # Sheet 4: Q3 多因素分析
    # ═══════════════════════════════════
    ws4 = wb.create_sheet("Q3_多因素分析")
    ws4.column_dimensions["A"].width = 15
    ws4.column_dimensions["B"].width = 25
    ws4.column_dimensions["C"].width = 12
    ws4.column_dimensions["D"].width = 16
    ws4.column_dimensions["E"].width = 16
    ws4.column_dimensions["F"].width = 16

    # 特征重要性
    headers_q3a = ["特征", "RF重要性", "RF置换重要性"]
    for i, h in enumerate(headers_q3a, 1):
        ws4.cell(row=1, column=i, value=h)
    header_style(ws4, 1, 3)

    rf_imp = q3.get("random_forest", {}).get("feature_importances", {})
    rf_perm = q3.get("random_forest", {}).get("feature_importances_permutation", {})
    for i, feat in enumerate(["BMI", "年龄", "身高", "体重"], 2):
        ws4.cell(row=i, column=1, value=feat)
        ws4.cell(row=i, column=2, value=round(rf_imp.get(feat, 0), 4))
        perm = rf_perm.get(feat, {})
        perm_val = perm.get("mean", 0) if isinstance(perm, dict) else 0
        ws4.cell(row=i, column=3, value=round(perm_val, 4))

    # 风险加权优化分组
    r = 8
    ws4.cell(row=r, column=1, value="风险加权优化").font = Font(bold=True)
    r += 1
    headers_q3b = ["BMI分组", "n", "中位达标(w)", "最早95%", "风险加权最优"]
    for i, h in enumerate(headers_q3b, 1):
        ws4.cell(row=r, column=i, value=h)
    header_style(ws4, r, 5)

    opt_groups = q3.get("risk_weighted_optimization", {}).get("groups", [])
    for i, g in enumerate(opt_groups, r + 1):
        ws4.cell(row=i, column=1, value=g.get("group", ""))
        ws4.cell(row=i, column=2, value=g.get("n", ""))
        ws4.cell(row=i, column=3, value=round(g.get("attainment_week_median", 0), 1))
        ws4.cell(row=i, column=4, value=round(g.get("earliest_95pct_week", 0), 1))
        ws4.cell(row=i, column=5, value=round(g.get("risk_weighted_optimal_week", 0), 1))

    # ═══════════════════════════════════
    # Sheet 5: Q4 女胎异常判定
    # ═══════════════════════════════════
    ws5 = wb.create_sheet("Q4_女胎异常判定")
    ws5.column_dimensions["A"].width = 20
    ws5.column_dimensions["B"].width = 15
    ws5.column_dimensions["C"].width = 15
    ws5.column_dimensions["D"].width = 15
    ws5.column_dimensions["E"].width = 15

    # 方法对比
    headers_q4 = ["方法", "准确率", "F1", "敏感度", "特异性"]
    for i, h in enumerate(headers_q4, 1):
        ws5.cell(row=1, column=i, value=h)
    header_style(ws5, 1, 5)

    a_rf = q4.get("method_a_weighted_rf", {})
    b_oc = q4.get("method_b_one_class_svm", {})
    ens_and = q4.get("ensemble", {}).get("AND_rule", {})
    ens_or = q4.get("ensemble", {}).get("OR_rule", {})

    methods = [
        ["加权RF (二分类)", a_rf.get("cv_accuracy"), a_rf.get("cv_f1"),
         a_rf.get("cv_sensitivity"), a_rf.get("cv_specificity")],
        ["One-Class SVM", b_oc.get("accuracy"), b_oc.get("f1"),
         b_oc.get("sensitivity"), b_oc.get("specificity")],
        ["集成 AND", ens_and.get("accuracy"), ens_and.get("f1"),
         ens_and.get("sensitivity"), ens_and.get("specificity")],
        ["集成 OR", ens_or.get("accuracy"), ens_or.get("f1"),
         ens_or.get("sensitivity"), "—"],
    ]
    for i, row in enumerate(methods, 2):
        for j, val in enumerate(row, 1):
            if val is not None:
                ws5.cell(row=i, column=j, value=round(val, 3) if isinstance(val, float) else val)

    # 特征重要性
    r = 8
    ws5.cell(row=r, column=1, value="特征重要性 (前10)").font = Font(bold=True)
    r += 1
    top_feats = a_rf.get("top_features", {})
    for i, (feat, imp) in enumerate(top_feats.items(), r):
        ws5.cell(row=i, column=1, value=feat)
        ws5.cell(row=i, column=2, value=round(imp, 4))

    # ═══════════════════════════════════
    # Sheet 6: Q2 左删失修正 (Round 15)
    # ═══════════════════════════════════
    ws6 = wb.create_sheet("Q2_左删失修正")
    ws6.column_dimensions["A"].width = 20
    ws6.column_dimensions["B"].width = 12
    ws6.column_dimensions["C"].width = 16
    ws6.column_dimensions["D"].width = 16
    ws6.column_dimensions["E"].width = 16
    ws6.column_dimensions["F"].width = 16

    ws6.cell(row=1, column=1, value="区间估计 (Round 15修正)").font = Font(bold=True, size=12)
    ws6.cell(row=2, column=1, value="旧结果(10w=0)已标记为不可靠: 系统性低估均值-2.28w")

    headers_q6 = ["BMI分组", "n", "下界中位(w)", "上界中位(w)", "推荐下限P25", "推荐上限P95"]
    for i, h in enumerate(headers_q6, 1):
        ws6.cell(row=4, column=i, value=h)
    header_style(ws6, 4, 6)

    groups_corr = q2_corr.get("groups_corrected", [])
    for i, g in enumerate(groups_corr, 5):
        ws6.cell(row=i, column=1, value=g.get("bmi_range", ""))
        ws6.cell(row=i, column=2, value=g.get("n", ""))
        ws6.cell(row=i, column=3, value=round(g.get("lower(10w=0)", {}).get("median", 0), 1))
        ws6.cell(row=i, column=4, value=round(g.get("upper(first_obs)", {}).get("median", 0), 1))
        ws6.cell(row=i, column=5, value=round(g.get("recommended_interval_lower_bound", {}).get("week", 0), 1))
        ws6.cell(row=i, column=6, value=round(g.get("recommended_interval_upper_bound", {}).get("week", 0), 1))

    # Round 14 finding note
    r = len(groups_corr) + 7
    ws6.cell(row=r, column=1, value="Round 14 早期轨迹验证关键发现:").font = Font(bold=True)
    ws6.cell(row=r+1, column=1, value="10w=0外推系统性低估达标时间 ±2.28w (RMSE=2.93), 100%低估")
    ws6.cell(row=r+2, column=1, value="CART 分割点 37.1 稳健(87.5% bootstrap), 39.2 不可靠(4-5%)")

    # 保存
    wb.save(str(XLSX_OUT))
    print(f"xlsx 输出已保存: {XLSX_OUT}")

if __name__ == "__main__":
    main()
